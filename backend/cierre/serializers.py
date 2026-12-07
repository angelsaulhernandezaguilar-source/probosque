from rest_framework import serializers

from .models import EvidenciaVerificacion, LISTA_VERIFICACION, VerificacionFinal, fecha_limite_actividades, fecha_limite_verificacion


class EvidenciaVerificacionSerializer(serializers.ModelSerializer):
    class Meta:
        model = EvidenciaVerificacion
        fields = ['id', 'foto']


class VerificacionFinalSerializer(serializers.ModelSerializer):
    """Lo que regresa GET /api/verificaciones-finales/ (HU-5.2-01)."""
    folio = serializers.CharField(source='solicitud.folio', read_only=True)
    resultado_texto = serializers.CharField(source='get_resultado_display', read_only=True)
    evidencias = EvidenciaVerificacionSerializer(many=True, read_only=True)
    segunda_ministracion = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = VerificacionFinal
        fields = [
            'solicitud', 'folio', 'fecha_visita', 'tecnico', 'superficie_trabajada', 'plantas_establecidas',
            'sobrevivencia', 'respuestas', 'observaciones', 'superficie_contratada', 'porcentaje', 'resultado',
            'resultado_texto', 'monto_final', 'segunda_ministracion', 'registrada_el', 'evidencias',
        ]


class RegistrarVerificacionSerializer(serializers.Serializer):
    """Cuerpo de POST /api/verificaciones-finales/registrar/ (multipart; respuestas como texto JSON)."""
    solicitud = serializers.IntegerField()
    fecha_visita = serializers.DateField()
    tecnico = serializers.CharField(max_length=150)
    superficie_trabajada = serializers.DecimalField(max_digits=10, decimal_places=2)
    plantas_establecidas = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    sobrevivencia = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, allow_null=True)
    respuestas = serializers.JSONField()
    observaciones = serializers.CharField(required=False, allow_blank=True)
    fotos = serializers.ListField(child=serializers.FileField(), required=False)


def guia_de(solicitud):
    """Lista de verificación y plazos de RO RHF 10.1 t) para la pantalla."""
    return {
        'lista': [{'clave': c, 'texto': t, 'fundamento': f} for c, t, f in LISTA_VERIFICACION],
        'fecha_limite_actividades': fecha_limite_actividades(solicitud),
        'fecha_limite_verificacion': fecha_limite_verificacion(solicitud),
    }
