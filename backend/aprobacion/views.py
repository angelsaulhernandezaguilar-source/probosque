import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from registro.models import Solicitud
from registro.serializers import SolicitudSerializer
from registro.views import aplicar_regla

from . import criterios_mfs
from .models import Dictamen, dictamenes_requeridos, hectareas, sobreposiciones_de
from .notificaciones import avisar_alta_beneficiario, avisar_faltantes, enviar_contrato
from .serializers import (
    AprobarListadoSerializer, DictamenSerializer, EnvioContratoSerializer, FaltantesSerializer,
    ReabrirListadoSerializer,
)

logger = logging.getLogger(__name__)


class ExpedienteViewSet(viewsets.GenericViewSet):
    """HU-2.1-01: la Delegación Regional coteja el expediente.
    No tiene lista propia: solo las dos acciones sobre una solicitud."""
    queryset = Solicitud.objects.select_related('convocatoria__programa').prefetch_related('documentos', 'dictamenes')
    serializer_class = SolicitudSerializer

    @extend_schema(request=None, responses=SolicitudSerializer)
    @action(detail=True, methods=['post'])
    def aceptar(self, request, pk=None):
        """POST /api/expedientes/<id>/aceptar/ · expediente completo: pasa a dictamen."""
        solicitud = self.get_object()
        return aplicar_regla(request, solicitud, solicitud.aceptar_expediente)

    @extend_schema(request=FaltantesSerializer, responses=SolicitudSerializer)
    @action(detail=True, methods=['post'])
    def rechazar(self, request, pk=None):
        """POST /api/expedientes/<id>/rechazar/ · con faltantes: el solicitante tiene plazo para subsanar."""
        datos = FaltantesSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        solicitud = self.get_object()
        faltantes = datos.validated_data['faltantes'].strip()
        respuesta = aplicar_regla(request, solicitud, solicitud.pedir_subsanacion, faltantes)
        # Si la ventanilla marcó documentos incorrectos, se avisa por correo (ya con el plazo calculado)
        if datos.validated_data['notificar']:
            respuesta.data['correo_enviado'] = avisar_faltantes(solicitud, faltantes)
        return respuesta

    @extend_schema(request={'multipart/form-data': EnvioContratoSerializer}, responses=SolicitudSerializer)
    @action(detail=True, methods=['post'], url_path='enviar-contrato')
    def enviar_contrato(self, request, pk=None):
        """POST /api/expedientes/<id>/enviar-contrato/ · HU-2.7-01: el Comité manda el contrato de adhesión
        (PDF) al correo del beneficiario junto con la notificación de que ya forma parte del programa."""
        datos = EnvioContratoSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        solicitud = self.get_object()
        # BENEFICIARIO solo se alcanza con ventanilla aceptada → dictamen favorable → listado definitivo
        if solicitud.estado != Solicitud.Estado.BENEFICIARIO:
            raise ValidationError({'non_field_errors': [
                'Solo se envía el contrato a personas beneficiarias: solicitudes aprobadas por el Comité en el listado definitivo.'
            ]})
        if datos.validated_data['folio_proyecto'] != solicitud.folio_proyecto:
            raise ValidationError({'folio_proyecto': [f'El folio de proyecto de esta solicitud es {solicitud.folio_proyecto}.']})
        numero = datos.validated_data['numero']
        try:
            enviar_contrato(solicitud, datos.validated_data['contrato'], numero, datos.validated_data['folio_proyecto'])
        except Exception:
            logger.exception('No se pudo enviar el contrato de %s', solicitud.folio)
            return Response(
                {'non_field_errors': ['No se pudo enviar el correo. Revisa la configuración del correo e inténtalo de nuevo.']},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        solicitud.anotar(
            f'Contrato de adhesión {numero} enviado a {solicitud.correo}. '
            f'La persona ya forma parte del programa (folio de proyecto {datos.validated_data["folio_proyecto"]}).',
            evento='CONTRATO_ENVIADO',
        )
        solicitud = Solicitud.objects.prefetch_related('documentos', 'dictamenes').get(pk=solicitud.pk)
        return Response(SolicitudSerializer(solicitud, context={'request': request}).data)


class DictamenViewSet(viewsets.ModelViewSet):
    """HU-2.3-01 y HU-2.4-01: el área técnica y la Unidad Jurídica emiten su dictamen (POST)
    y consultan los emitidos (GET)."""
    queryset = Dictamen.objects.select_related('solicitud')
    serializer_class = DictamenSerializer
    filterset_fields = ['solicitud', 'tipo', 'resultado']
    http_method_names = ['get', 'post', 'head', 'options']  # un dictamen emitido no se edita ni se borra

    @extend_schema(
        parameters=[OpenApiParameter('solicitud', int, required=True, description='id de la solicitud')],
        responses=None,
    )
    @action(detail=False, methods=['get'], url_path='evaluacion-tecnica')
    def evaluacion_tecnica(self, request):
        """GET /api/dictamenes/evaluacion-tecnica/?solicitud=<id> · HU-2.3-01: lo que necesita la pantalla
        del dictamen técnico (RO MFS 8.1.1.3): tablas de criterios que aplican, superficie del polígono,
        sobreposiciones y sugerencias. No guarda nada."""
        try:
            solicitud = Solicitud.objects.select_related('convocatoria__programa').get(pk=request.query_params.get('solicitud'))
        except (Solicitud.DoesNotExist, ValueError, TypeError):
            raise ValidationError({'solicitud': ['No existe esa solicitud.']})
        if Dictamen.Tipo.TECNICO not in dictamenes_requeridos(solicitud):
            raise ValidationError({'solicitud': ['Este programa todavía no tiene dictamen técnico en el sistema.']})

        datos = solicitud.datos_programa or {}
        sobreposiciones = sobreposiciones_de(solicitud)
        sugeridos = criterios_mfs.sugerencias(datos)
        tabla_auto, numero_auto = criterios_mfs.CRITERIO_SOBREPOSICION
        tablas = []
        for clave in criterios_mfs.tablas_de(datos):
            criterios = []
            for numero, texto, si, no in criterios_mfs.TABLAS[clave]['criterios']:
                automatico = solicitud.poligono is not None and (clave, numero) == (tabla_auto, numero_auto)
                criterios.append({
                    'numero': numero, 'texto': texto, 'si': si, 'no': no,
                    'automatico': automatico,  # lo contesta PostGIS: la pantalla no deja cambiarlo
                    'valor': (not sobreposiciones) if automatico else None,
                    'sugerido': sugeridos.get(clave, {}).get(numero, False),
                })
            tablas.append({'clave': clave, 'titulo': criterios_mfs.TABLAS[clave]['titulo'], 'criterios': criterios})

        minima = criterios_mfs.superficie_minima(datos)
        return Response({
            'solicitud': solicitud.id,
            'superficie_total': hectareas(solicitud.poligono) if solicitud.poligono else None,
            'superficie_declarada': datos.get('superficiePredio'),
            'superficie_minima': minima,
            'pide_superficie_arbolada': criterios_mfs.pide_estudio_tecnico(datos),
            'sobreposiciones': sobreposiciones,
            'tablas': tablas,
        })


class ListadoViewSet(viewsets.ViewSet):
    """HU-2.5-01: el Comité aprueba (o reabre) el listado definitivo de una convocatoria.
    Las aprobadas pasan a BENEFICIARIO con su folio de proyecto y monto. Todo o nada (transaction.atomic):
    si una solicitud falla, ninguna cambia."""

    def _respuesta(self, request, ids):
        solicitudes = Solicitud.objects.filter(pk__in=ids).prefetch_related('documentos', 'dictamenes').select_related('convocatoria__programa')
        return Response(SolicitudSerializer(solicitudes, many=True, context={'request': request}).data)

    @extend_schema(request=AprobarListadoSerializer, responses=None)
    @action(detail=False, methods=['post'])
    def aprobar(self, request):
        """POST /api/listados/aprobar/ · {convocatoria, aprobadas: [{solicitud, folio_proyecto, monto}]}"""
        datos = AprobarListadoSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        convocatoria = datos.validated_data['convocatoria']
        aprobadas = datos.validated_data['aprobadas']
        ids = [a['solicitud'] for a in aprobadas]
        encontradas = {s.pk: s for s in Solicitud.objects.filter(pk__in=ids, convocatoria_id=convocatoria)}
        faltan = [i for i in ids if i not in encontradas]
        if faltan:
            raise ValidationError({'aprobadas': [f'Las solicitudes {faltan} no son de la convocatoria {convocatoria}.']})
        try:
            with transaction.atomic():
                for a in aprobadas:
                    encontradas[a['solicitud']].aprobar_por_comite(a['folio_proyecto'], a['monto'])
        except DjangoValidationError as error:
            raise ValidationError({'non_field_errors': error.messages})
        # Los correos van después de guardar: si uno falla, la aprobación no se deshace
        sin_correo = [s.folio for s in encontradas.values() if not avisar_alta_beneficiario(s)]
        respuesta = self._respuesta(request, ids)
        return Response({'solicitudes': respuesta.data, 'sin_correo': sin_correo})

    @extend_schema(request=ReabrirListadoSerializer, responses=SolicitudSerializer(many=True))
    @action(detail=False, methods=['post'])
    def reabrir(self, request):
        """POST /api/listados/reabrir/ · {convocatoria}: las beneficiarias de esa convocatoria regresan a JURIDICO_FAVORABLE."""
        datos = ReabrirListadoSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        beneficiarias = list(Solicitud.objects.filter(
            convocatoria_id=datos.validated_data['convocatoria'], estado=Solicitud.Estado.BENEFICIARIO,
        ))
        try:
            with transaction.atomic():
                for solicitud in beneficiarias:
                    solicitud.quitar_del_listado()
        except DjangoValidationError as error:
            raise ValidationError({'non_field_errors': error.messages})
        return self._respuesta(request, [s.pk for s in beneficiarias])
