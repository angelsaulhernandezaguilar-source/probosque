import logging

from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from registro.models import Solicitud
from registro.serializers import SolicitudSerializer
from registro.views import aplicar_regla

from .models import Dictamen
from .notificaciones import avisar_faltantes, enviar_contrato
from .serializers import DictamenSerializer, EnvioContratoSerializer, FaltantesSerializer

logger = logging.getLogger(__name__)


class ExpedienteViewSet(viewsets.GenericViewSet):
    """HU-2.1-01: la Delegación Regional coteja el expediente.
    No tiene lista propia: solo las dos acciones sobre una solicitud."""
    queryset = Solicitud.objects.select_related('convocatoria__programa').prefetch_related('documentos')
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
        # JURIDICO_FAVORABLE solo se alcanza después de que la ventanilla aceptó el expediente (EN_DICTAMEN).
        # El listado definitivo todavía vive en el navegador del Comité, así que eso lo revisa el frontend.
        if solicitud.estado != Solicitud.Estado.JURIDICO_FAVORABLE:
            raise ValidationError({'non_field_errors': [
                'Solo se envía el contrato a solicitudes cotejadas por la ventanilla y con dictamen jurídico favorable.'
            ]})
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
        solicitud = Solicitud.objects.prefetch_related('documentos').get(pk=solicitud.pk)
        return Response(SolicitudSerializer(solicitud, context={'request': request}).data)


class DictamenViewSet(viewsets.ModelViewSet):
    """HU-2.4-01: la Unidad Jurídica emite el dictamen (POST) y consulta los emitidos (GET)."""
    queryset = Dictamen.objects.select_related('solicitud')
    serializer_class = DictamenSerializer
    filterset_fields = ['solicitud', 'tipo', 'resultado']
    http_method_names = ['get', 'post', 'head', 'options']  # un dictamen emitido no se edita ni se borra
