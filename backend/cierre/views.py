from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from registro.models import Solicitud

from .models import VerificacionFinal, registrar_verificacion
from .serializers import RegistrarVerificacionSerializer, VerificacionFinalSerializer, guia_de


def _solicitud(pk):
    try:
        return Solicitud.objects.select_related('convocatoria__programa').get(pk=pk)
    except (Solicitud.DoesNotExist, ValueError, TypeError):
        raise ValidationError({'solicitud': ['No existe esa solicitud.']})


class VerificacionFinalViewSet(viewsets.ViewSet):
    """HU-5.2-01 · Verificación técnica final en campo (Delegación Regional, Restauración).
      GET  /api/verificaciones-finales/?solicitud=<id>
      GET  /api/verificaciones-finales/guia/?solicitud=<id>   → lista de verificación y fechas límite
      POST /api/verificaciones-finales/registrar/  (multipart) → crea o corrige la verificación"""

    def list(self, request):
        verificaciones = VerificacionFinal.objects.select_related('solicitud').prefetch_related('evidencias')
        if request.query_params.get('solicitud'):
            verificaciones = verificaciones.filter(solicitud_id=request.query_params['solicitud'])
        return Response(VerificacionFinalSerializer(verificaciones, many=True, context={'request': request}).data)

    @extend_schema(parameters=[OpenApiParameter('solicitud', int, required=True)], responses=None)
    @action(detail=False, methods=['get'])
    def guia(self, request):
        return Response(guia_de(_solicitud(request.query_params.get('solicitud'))))

    @extend_schema(request={'multipart/form-data': RegistrarVerificacionSerializer}, responses=VerificacionFinalSerializer)
    @action(detail=False, methods=['post'])
    def registrar(self, request):
        datos = RegistrarVerificacionSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        d = dict(datos.validated_data)
        solicitud = _solicitud(d.pop('solicitud'))
        d.pop('fotos', None)
        d.setdefault('plantas_establecidas', None)
        d.setdefault('sobrevivencia', None)
        d.setdefault('observaciones', '')
        if not isinstance(d['respuestas'], dict):
            raise ValidationError({'respuestas': ['Manda un objeto {clave: true/false}.']})
        try:
            verificacion = registrar_verificacion(solicitud, d, request.FILES.getlist('fotos'))
        except DjangoValidationError as error:
            raise ValidationError(getattr(error, 'message_dict', {'non_field_errors': error.messages}))
        return Response(VerificacionFinalSerializer(verificacion, context={'request': request}).data)
