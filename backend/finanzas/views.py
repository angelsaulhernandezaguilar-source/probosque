from django.core.exceptions import ObjectDoesNotExist, ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from registro.models import Solicitud

from .models import (
    Ministracion, Reintegro, SoporteMinistracion, SoporteReintegro, ajustar_segunda_ps, asignar_esquema, esquemas_de,
)
from .notificaciones import avisar_pago_disponible, avisar_reintegro
from .serializers import (
    AsignarEsquemaSerializer, DevolucionSerializer, MinistracionSerializer, RegistrarPagoSerializer,
    RegistrarReintegroSerializer, ReintegroSerializer, ResolverExclusionSerializer, SolicitarExclusionSerializer,
    SubirSoporteSerializer,
)


def validar(objeto):
    """full_clean() = campos obligatorios + clean() del modelo. Un error de Django se vuelve un 400 de la API."""
    try:
        objeto.full_clean()
    except DjangoValidationError as error:
        raise ValidationError(getattr(error, 'message_dict', {'non_field_errors': error.messages}))


def error_400(mensaje):
    return ValidationError({'non_field_errors': [mensaje] if isinstance(mensaje, str) else mensaje})


class MinistracionViewSet(viewsets.ReadOnlyModelViewSet):
    """Módulo 4.1 · Ministraciones (cada acción la hace un rol distinto).
      GET  /api/ministraciones/?solicitud=&estado=         → consulta (todos los roles)
      GET  /api/ministraciones/esquemas/?solicitud=<id>    → HU-4.1-01 esquemas que permiten las RO
      POST /api/ministraciones/asignar/ {solicitud, esquema} → HU-4.1-01 el Comité asigna el esquema
      POST /api/ministraciones/<id>/soportes/ multipart     → HU-4.1-02 Servicios Ambientales adjunta un soporte
      POST /api/ministraciones/<id>/turnar/                 → HU-4.1-02 turna la solicitud de cheque a Finanzas
      POST /api/ministraciones/<id>/pagar/ multipart        → HU-4.1-03 Finanzas registra el cheque o depósito
      POST /api/ministraciones/<id>/notificar/              → HU-4.1-04 la Ventanilla avisa a la persona"""

    queryset = Ministracion.objects.select_related('solicitud__convocatoria__programa').prefetch_related('soportes')
    serializer_class = MinistracionSerializer
    filterset_fields = ['solicitud', 'estado']

    def respuesta(self, ministracion):
        ministracion.refresh_from_db()
        return Response(self.get_serializer(ministracion).data)

    # ---------- HU-4.1-01 ----------

    @extend_schema(parameters=[OpenApiParameter('solicitud', int, required=True)], responses=None)
    @action(detail=False, methods=['get'])
    def esquemas(self, request):
        solicitud = get_object_or_404(Solicitud, pk=request.query_params.get('solicitud'))
        return Response([
            {'clave': e['clave'], 'nombre': e['nombre'], 'montos': [str(m) for m in e['montos']]}
            for e in esquemas_de(solicitud)
        ])

    @extend_schema(request=AsignarEsquemaSerializer, responses=MinistracionSerializer(many=True))
    @action(detail=False, methods=['post'])
    def asignar(self, request):
        datos = AsignarEsquemaSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        solicitud = get_object_or_404(Solicitud, pk=datos.validated_data['solicitud'])
        try:
            with transaction.atomic():  # se borran las anteriores y se crean las nuevas, o nada
                ministraciones = asignar_esquema(solicitud, datos.validated_data['esquema'])
                montos = ', '.join(f'${m.monto:,.2f}' for m in ministraciones)
                solicitud.anotar(
                    f'El Comité asignó el esquema de pago "{ministraciones[0].esquema}": {montos}.',
                    evento='MINISTRACIONES_ASIGNADAS',
                )
        except DjangoValidationError as error:
            raise ValidationError(getattr(error, 'message_dict', {'non_field_errors': error.messages}))
        return Response(self.get_serializer(ministraciones, many=True).data, status=status.HTTP_201_CREATED)

    # ---------- HU-4.1-02 ----------

    @extend_schema(request={'multipart/form-data': SubirSoporteSerializer}, responses=MinistracionSerializer)
    @action(detail=True, methods=['post'])
    def soportes(self, request, pk=None):
        ministracion = self.get_object()
        datos = SubirSoporteSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        soporte = SoporteMinistracion(ministracion=ministracion, **datos.validated_data)
        validar(soporte)
        soporte.save()
        return self.respuesta(ministracion)

    @extend_schema(request=None, responses=MinistracionSerializer)
    @action(detail=True, methods=['post'])
    def turnar(self, request, pk=None):
        ministracion = self.get_object()
        motivos = ministracion.revisar_turno()
        if motivos:
            raise error_400(motivos)
        with transaction.atomic():
            ajuste = ajustar_segunda_ps(ministracion)  # Plantaciones: parte proporcional a lo ejecutado (RO PS 7.2)
            ministracion.estado = Ministracion.Estado.EN_TRAMITE
            ministracion.turnada_el = timezone.localdate()
            ministracion.save(update_fields=['estado', 'turnada_el'])
            ministracion.solicitud.anotar(
                f'Servicios Ambientales integró los soportes de la solicitud de cheque de la ministración '
                f'{ministracion.numero} (${ministracion.monto:,.2f}) y la turnó a la Dirección de Administración y Finanzas.'
                f'{ajuste}',
                evento='SOLICITUD_CHEQUE_TURNADA',
            )
        return self.respuesta(ministracion)

    # ---------- HU-4.1-03 ----------

    @extend_schema(request={'multipart/form-data': RegistrarPagoSerializer}, responses=MinistracionSerializer)
    @action(detail=True, methods=['post'])
    def pagar(self, request, pk=None):
        ministracion = self.get_object()
        if ministracion.estado != Ministracion.Estado.EN_TRAMITE:
            raise error_400('Solo se paga una ministración cuya solicitud de cheque ya se turnó a Finanzas.')
        datos = RegistrarPagoSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        for campo, valor in datos.validated_data.items():
            setattr(ministracion, campo, valor)
        ministracion.estado = Ministracion.Estado.PAGADA
        validar(ministracion)
        with transaction.atomic():
            ministracion.save()
            ministracion.solicitud.anotar(
                f'Finanzas registró el pago de la ministración {ministracion.numero}: '
                f'{ministracion.get_forma_pago_display().lower()} por ${ministracion.importe:,.2f} '
                f'el {ministracion.pagada_el:%d/%m/%Y} (referencia {ministracion.referencia}).',
                evento='PAGO_REGISTRADO',
            )
        return self.respuesta(ministracion)

    # ---------- HU-4.1-04 ----------

    @extend_schema(request=None, responses=MinistracionSerializer)
    @action(detail=True, methods=['post'])
    def notificar(self, request, pk=None):
        ministracion = self.get_object()
        if ministracion.estado != Ministracion.Estado.PAGADA:
            raise error_400('Solo se notifican pagos ya registrados por Finanzas.')
        if not avisar_pago_disponible(ministracion):
            raise error_400('No se pudo enviar el correo. Intenta de nuevo o avisa por teléfono a la persona.')
        with transaction.atomic():
            ministracion.notificada_el = timezone.localdate()
            ministracion.save(update_fields=['notificada_el'])
            ministracion.solicitud.anotar(
                f'La Delegación Regional Forestal avisó a la persona que la ministración {ministracion.numero} '
                f'(${ministracion.importe:,.2f}) está disponible.',
                evento='PAGO_NOTIFICADO',
            )
        return self.respuesta(ministracion)


class ReintegroViewSet(viewsets.GenericViewSet, mixins.ListModelMixin):
    """Módulo 4.2 · Reintegros.
      GET  /api/reintegros/?solicitud=<id>   → HU-4.2-01 consulta de la Unidad Jurídica
      POST /api/reintegros/  multipart        → HU-4.2-01 registra el reintegro y notifica a la persona
      GET  /api/reintegros/mios/              → HU-4.2-02 la persona beneficiaria consulta (con su token)"""

    queryset = Reintegro.objects.select_related('solicitud').prefetch_related('soportes')
    serializer_class = ReintegroSerializer
    filterset_fields = ['solicitud', 'bloqueo']

    @extend_schema(request={'multipart/form-data': RegistrarReintegroSerializer}, responses=ReintegroSerializer)
    def create(self, request):
        datos = RegistrarReintegroSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        d = dict(datos.validated_data)
        soportes = [SoporteReintegro(archivo=archivo) for archivo in d.pop('soportes', [])]
        solicitud = get_object_or_404(Solicitud, pk=d.pop('solicitud'))
        reintegro = Reintegro(solicitud=solicitud, **d)
        reintegro.motivo = reintegro.motivo.strip()
        reintegro.clabe = reintegro.clabe.strip()
        validar(reintegro)
        if not soportes:
            raise ValidationError({'soportes': ['Adjunta al menos un soporte (por ejemplo, el acuerdo del Comité).']})
        for soporte in soportes:
            try:
                soporte.clean()
            except DjangoValidationError:
                raise ValidationError({'soportes': [f'{soporte.archivo.name}: los soportes deben ser PDF, JPG o PNG.']})

        with transaction.atomic():
            reintegro.save()
            for soporte in soportes:
                soporte.reintegro = reintegro
                soporte.save()
            solicitud.anotar(
                f'La Unidad Jurídica requirió el reintegro de ${reintegro.importe:,.2f} '
                f'({reintegro.get_causa_display().lower()}).'
                + (' Se registró el bloqueo para nuevas postulaciones.' if reintegro.bloqueo else ''),
                evento='REINTEGRO_NOTIFICADO',
            )
        respuesta = self.get_serializer(reintegro).data
        respuesta['correo_enviado'] = avisar_reintegro(reintegro)
        return Response(respuesta, status=status.HTTP_201_CREATED)

    def _paso(self, request, serializer, accion):
        """Un paso de la devolución o de la salida del Listado de Incumplidas: valida, ejecuta y regresa el reintegro."""
        reintegro = self.get_object()
        datos = serializer(data=request.data)
        datos.is_valid(raise_exception=True)
        try:
            accion(reintegro, datos.validated_data)
        except DjangoValidationError as error:
            raise ValidationError(getattr(error, 'message_dict', {'non_field_errors': error.messages}))
        return Response(self.get_serializer(reintegro).data)

    @extend_schema(request={'multipart/form-data': DevolucionSerializer}, responses=ReintegroSerializer)
    @action(detail=True, methods=['post'])
    def devolucion(self, request, pk=None):
        """HU-4.2-01 · Registra que la persona ya devolvió el dinero (fecha y comprobante del depósito)."""
        return self._paso(request, DevolucionSerializer,
                          lambda r, d: r.registrar_devolucion(d['devuelto_el'], d['comprobante']))

    @extend_schema(request={'multipart/form-data': SolicitarExclusionSerializer}, responses=ReintegroSerializer)
    @action(detail=True, methods=['post'], url_path='solicitar-exclusion')
    def solicitar_exclusion(self, request, pk=None):
        """RO PS 8.1.9 · La persona pide salir del Listado de Personas Beneficiarias Incumplidas (escrito libre)."""
        return self._paso(request, SolicitarExclusionSerializer, lambda r, d: r.solicitar_exclusion(d['escrito']))

    @extend_schema(request={'multipart/form-data': ResolverExclusionSerializer}, responses=ReintegroSerializer)
    @action(detail=True, methods=['post'], url_path='resolver-exclusion')
    def resolver_exclusion(self, request, pk=None):
        """RO PS 8.1.9 · El Comité aprueba o niega la salida, con su acuerdo en PDF."""
        return self._paso(request, ResolverExclusionSerializer,
                          lambda r, d: r.resolver_exclusion(d['aprobada'], d['acuerdo']))

    @extend_schema(responses=ReintegroSerializer(many=True))
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def mios(self, request):
        try:
            solicitud = request.user.beneficiario  # como en /api/reportes/mios/
        except ObjectDoesNotExist:
            raise PermissionDenied('Esta cuenta no está ligada a una solicitud aprobada.')
        return Response(self.get_serializer(self.get_queryset().filter(solicitud=solicitud), many=True).data)
