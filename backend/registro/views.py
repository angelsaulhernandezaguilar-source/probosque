# Un ViewSet agrupa en una clase las rutas de un recurso. Es como un router de Express con
# router.get('/'), router.get('/:id'), router.post('/')... pero DRF las arma solo.
from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db import transaction
from django.core.exceptions import ObjectDoesNotExist
from rest_framework.authtoken.models import Token
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny

from .filtros import ConvocatoriaFiltro, SolicitudFiltro
from .models import Convocatoria, Documento, Programa, Solicitud
from .serializers import ConvocatoriaSerializer, DocumentoSerializer, ProgramaSerializer, SolicitudSerializer


def cuenta_beneficiario_activa(solicitud):
    """HU-2.5-01: la cuenta es para personas beneficiarias, es decir, solicitudes que el Comité aprobó en el
    listado definitivo (estado BENEFICIARIO). Ese estado ya implica ventanilla aceptada y dictamen favorable.
    Si el Comité reabre el listado, la cuenta queda sin acceso hasta que lo vuelva a aprobar."""
    # Con baja también entra: necesita ver su requerimiento de reintegro (HU-4.2-02)
    if solicitud.estado not in (Solicitud.Estado.BENEFICIARIO, Solicitud.Estado.BAJA):
        raise ValidationError(
            {'folio': 'La solicitud todavía no ha sido aprobada por el Comité en el listado definitivo.'}
        )


@extend_schema(request=None, responses=None)
@api_view(['POST'])
@permission_classes([AllowAny])
def registrar_beneficiario(request):
    correo = str(request.data.get('correo', '')).strip().lower()
    clave = str(request.data.get('clave', ''))
    folio = str(request.data.get('folio', '')).strip().upper()

    if not correo or not clave or not folio:
        raise ValidationError({'non_field_errors': 'Correo, contraseña y folio son obligatorios.'})
    if len(clave) < 8:
        raise ValidationError({'clave': 'La contraseña debe tener al menos 8 caracteres.'})

    try:
        solicitud = Solicitud.objects.select_related('convocatoria__programa').get(folio=folio)
    except Solicitud.DoesNotExist:
        raise ValidationError({'folio': 'No existe una solicitud con ese folio.'})

    cuenta_beneficiario_activa(solicitud)
    if solicitud.usuario_id:
        raise ValidationError({'folio': 'Esta solicitud ya tiene una cuenta registrada.'})
    if User.objects.filter(username=correo).exists():
        raise ValidationError({'correo': 'Ya existe una cuenta con este correo.'})
    if solicitud.correo.strip().lower() != correo:
        raise ValidationError({'correo': 'El correo no coincide con el registrado en la solicitud.'})

    with transaction.atomic():
        usuario = User.objects.create_user(
            username=correo,
            email=correo,
            password=clave,
            first_name=solicitud.nombres,
            last_name=f'{solicitud.primer_apellido} {solicitud.segundo_apellido}'.strip(),
        )
        solicitud.usuario = usuario
        solicitud.save(update_fields=['usuario'])
        token, _ = Token.objects.get_or_create(user=usuario)

    return Response({
        'token': token.key,
        'usuario': {
            'correo': usuario.email,
            'nombre': f'{usuario.first_name} {usuario.last_name}'.strip(),
            'rol': 'solicitante',
            'folio': solicitud.folio,
        },
    }, status=201)


@extend_schema(request=None, responses=None)
@api_view(['POST'])
@permission_classes([AllowAny])
def ingresar_beneficiario(request):
    correo = str(request.data.get('correo', '')).strip().lower()
    clave = str(request.data.get('clave', ''))
    usuario = authenticate(username=correo, password=clave)
    if usuario is None:
        raise ValidationError({'non_field_errors': 'Correo o contraseña incorrectos.'})

    try:
        solicitud = usuario.beneficiario
    except ObjectDoesNotExist:
        raise ValidationError({'non_field_errors': 'Esta cuenta no está asociada a una solicitud aprobada.'})

    cuenta_beneficiario_activa(solicitud)
    token, _ = Token.objects.get_or_create(user=usuario)
    return Response({
        'token': token.key,
        'usuario': {
            'correo': usuario.email,
            'nombre': f'{usuario.first_name} {usuario.last_name}'.strip(),
            'rol': 'solicitante',
            'folio': solicitud.folio,
        },
    })


def solicitud_del_solicitante(folio, correo):
    """Subsanación sin cuenta: la persona solicitante se identifica con el folio de su acuse y el correo que
    escribió al registrarse (las cuentas solo existen para beneficiarios). Si alguno no coincide se responde
    lo mismo, para no revelar si el folio existe."""
    folio = str(folio or '').strip().upper()
    correo = str(correo or '').strip()
    if not folio or not correo:
        raise ValidationError({'non_field_errors': 'Escribe el folio de tu acuse y el correo con que te registraste.'})
    solicitud = (
        Solicitud.objects.select_related('convocatoria__programa')
        .prefetch_related('documentos', 'dictamenes')
        .filter(folio=folio, correo__iexact=correo)  # iexact = sin distinguir mayúsculas
        .first()
    )
    if solicitud is None:
        raise NotFound('No encontramos una solicitud con ese folio y ese correo. Revisa los dos datos en tu acuse.')
    return solicitud


def aplicar_regla(request, solicitud, regla, *args):
    """Ejecuta un método del modelo (aceptar, rechazar...) y responde con la solicitud actualizada.
    Si la regla no se cumple, el ValidationError de Django se convierte en un 400 de la API."""
    try:
        regla(*args)
    except DjangoValidationError as error:
        raise ValidationError({'non_field_errors': error.messages})
    # Se vuelve a leer de la base: el prefetch_related guardó la lista de documentos de ANTES del cambio
    solicitud = Solicitud.objects.prefetch_related('documentos', 'dictamenes').get(pk=solicitud.pk)
    return Response(SolicitudSerializer(solicitud, context={'request': request}).data)


class ProgramaViewSet(viewsets.ReadOnlyModelViewSet):
    """Catálogo de los 6 programas (solo lectura)."""
    queryset = Programa.objects.all()
    serializer_class = ProgramaSerializer


class ConvocatoriaViewSet(viewsets.ModelViewSet):
    """HU-1.1-01: la Dirección General publica (POST). HU-1.1-02: el público consulta (GET)."""
    queryset = Convocatoria.objects.select_related('programa')
    serializer_class = ConvocatoriaSerializer
    filterset_class = ConvocatoriaFiltro
    http_method_names = ['get', 'post', 'patch', 'head', 'options']  # sin DELETE: lo publicado no se borra


class SolicitudViewSet(viewsets.ModelViewSet):
    """HU-1.2-01: el solicitante registra (POST). HU-1.2-02: la ventanilla consulta (GET)."""
    # select_related y prefetch_related traen convocatoria, programa y documentos en pocas consultas
    queryset = Solicitud.objects.select_related('convocatoria__programa', 'priorizacion').prefetch_related('documentos', 'dictamenes')
    serializer_class = SolicitudSerializer
    filterset_class = SolicitudFiltro
    http_method_names = ['get', 'post', 'head', 'options']  # el estado cambia solo con las acciones

    @extend_schema(request=None, responses=SolicitudSerializer)
    @action(detail=True, methods=['post'])
    def reenviar(self, request, pk=None):
        """POST /api/solicitudes/<id>/reenviar/ · el solicitante atiende los faltantes dentro del plazo.
        Multipart: "correo" (obligatorio, el de la solicitud) y, opcionales, un campo por tipo de documento
        (curp, validacionSig...) con sus archivos nuevos."""
        solicitud = self.get_object()
        # Mismo candado que /consultar/: solo quien conoce el correo de la solicitud puede reenviar
        correo = str(request.data.get('correo', '')).strip().lower()
        if correo != solicitud.correo.strip().lower():
            raise ValidationError({'correo': 'El correo no coincide con el registrado en la solicitud.'})
        # request.FILES es como req.files de multer: getlist() da todos los archivos de un mismo campo
        archivos = {tipo: request.FILES.getlist(tipo) for tipo in request.FILES}
        return aplicar_regla(request, solicitud, solicitud.reenviar_documentacion, archivos)


    @extend_schema(request=None, responses=SolicitudSerializer)
    @action(detail=False, methods=['post'])
    def consultar(self, request):
        """POST /api/solicitudes/consultar/ {"folio": "...", "correo": "..."} · Mi estatus sin cuenta.
        Es POST y no GET para que el correo no viaje en la dirección (quedaría en el historial y en los logs)."""
        solicitud = solicitud_del_solicitante(request.data.get('folio'), request.data.get('correo'))
        return Response(SolicitudSerializer(solicitud, context={'request': request}).data)


class DocumentoViewSet(viewsets.ModelViewSet):
    """HU-1.2-01 y HU-1.3-01: carga de documentos y polígono SIG (multipart/form-data)."""
    queryset = Documento.objects.all()
    serializer_class = DocumentoSerializer
    filterset_fields = ['solicitud', 'tipo']
    http_method_names = ['get', 'post', 'head', 'options']
