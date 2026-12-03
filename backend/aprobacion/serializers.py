from rest_framework import serializers

from registro.serializers import ReglasDelModeloMixin

from .models import CuentaBancaria, Dictamen


class AprobadaSerializer(serializers.Serializer):
    solicitud = serializers.IntegerField()
    folio_proyecto = serializers.CharField(max_length=30)
    monto = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)


class AprobarListadoSerializer(serializers.Serializer):
    """Cuerpo de POST /api/listados/aprobar/ (HU-2.5-01): las solicitudes que el Comité aprobó."""
    convocatoria = serializers.IntegerField()
    aprobadas = AprobadaSerializer(many=True, allow_empty=False)


class ReabrirListadoSerializer(serializers.Serializer):
    """Cuerpo de POST /api/listados/reabrir/."""
    convocatoria = serializers.IntegerField()


class EnvioContratoSerializer(serializers.Serializer):
    """Cuerpo de POST /api/expedientes/<id>/enviar-contrato/ (HU-2.7-01, multipart)."""
    contrato = serializers.FileField(help_text='Contrato de adhesión en PDF, generado con la plantilla del sistema.')
    numero = serializers.CharField(max_length=40, help_text='Número de contrato, por ejemplo CA-MFS-2026-P001.')
    folio_proyecto = serializers.CharField(max_length=40, help_text='Folio de proyecto que asignó el Comité.')

    def validate_contrato(self, archivo):
        if not archivo.name.lower().endswith('.pdf'):
            raise serializers.ValidationError('El contrato debe ser un archivo PDF.')
        if archivo.size > 5 * 1024 * 1024:
            raise serializers.ValidationError('El PDF no puede pesar más de 5 MB.')
        return archivo


class FaltantesSerializer(serializers.Serializer):
    """Cuerpo de POST /api/expedientes/<id>/rechazar/ (HU-2.1-01: aviso de faltantes)."""
    faltantes = serializers.CharField(help_text='Qué documentos faltan o qué hay que corregir.')
    notificar = serializers.BooleanField(
        default=False, help_text='Si es true, se manda por correo la lista de faltantes al solicitante.'
    )


class DictamenSerializer(ReglasDelModeloMixin, serializers.ModelSerializer):
    folio = serializers.CharField(source='solicitud.folio', read_only=True)

    class Meta:
        model = Dictamen
        fields = [
            'id', 'solicitud', 'folio', 'tipo', 'resultado', 'observaciones', 'fecha',
            # HU-2.3-01: solo el dictamen técnico. Superficie total, sobreposiciones y puntaje los calcula el sistema.
            'superficie_arbolada', 'evaluacion', 'superficie_total', 'sobreposiciones', 'puntaje',
        ]
        read_only_fields = ['superficie_total', 'sobreposiciones', 'puntaje']
