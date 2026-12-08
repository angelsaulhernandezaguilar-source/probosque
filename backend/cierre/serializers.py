from rest_framework import serializers

from .models import (
    PORCENTAJE_MINIMO, EvidenciaVerificacion, VerificacionFinal, fecha_limite_actividades, fecha_limite_verificacion, lista_de,
    motivo_sin_verificacion,
)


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
    huella_valida = serializers.BooleanField(read_only=True)  # False si alguien cambió un dato después de firmar

    class Meta:
        model = VerificacionFinal
        fields = [
            'solicitud', 'folio', 'fecha_visita', 'tecnico', 'superficie_trabajada', 'plantas_establecidas',
            'sobrevivencia', 'respuestas', 'observaciones', 'superficie_contratada', 'porcentaje', 'resultado',
            'resultado_texto', 'monto_final', 'segunda_ministracion', 'registrada_el', 'evidencias',
            'firmada_en', 'huella', 'huella_valida',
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
    firmo = serializers.BooleanField(default=False, help_text='El técnico firma electrónicamente el acta.')
    fotos = serializers.ListField(child=serializers.FileField(), required=False)


def guia_de(solicitud):
    """Lista de verificación y plazos de RO RHF 10.1 t) para la pantalla."""
    contrato = getattr(solicitud, 'contrato', None)
    return {
        'bloqueo': motivo_sin_verificacion(solicitud),
        'superficie_contratada': contrato.superficie if contrato else None,
        'monto_aprobado': solicitud.monto_aprobado,
        'porcentaje_minimo': PORCENTAJE_MINIMO,
        'lista': [{'clave': c, 'texto': t, 'fundamento': f} for c, t, f in lista_de(solicitud)],
        'fecha_limite_actividades': fecha_limite_actividades(solicitud),
        'fecha_limite_verificacion': fecha_limite_verificacion(solicitud),
    }
