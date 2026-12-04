# Módulo 2 · Aprobación (servicios 2.1 a 2.9)
# Por ahora: HU-2.4-01 (dictamen jurídico). La HU-2.1-01 (cotejo) usa los métodos de Solicitud.
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from registro.models import Convocatoria, Solicitud
from registro.validadores import clabe_valida


class CuentaBancaria(models.Model):
    solicitud = models.OneToOneField(
        Solicitud,
        on_delete=models.PROTECT,
        related_name='cuenta_bancaria',
    )
    clabe = models.CharField(max_length=18)
    titular = models.CharField(max_length=200)
    banco = models.CharField(max_length=100, blank=True)
    fecha_registro = models.DateField(default=timezone.localdate)

    class Meta:
        verbose_name = 'cuenta bancaria'
        verbose_name_plural = 'cuentas bancarias'

    def clean(self):
        if not clabe_valida(self.clabe):
            raise ValidationError({
                'clabe': 'La CLABE debe tener 18 dígitos y un dígito de control válido.',
            })


class Dictamen(models.Model):
    """N11 y N14: dictamen técnico (HU-2.3-01, pendiente) y jurídico (HU-2.4-01)."""

    class Tipo(models.TextChoices):
        TECNICO = 'TECNICO', 'Técnico'
        JURIDICO = 'JURIDICO', 'Jurídico'

    class Resultado(models.TextChoices):
        FAVORABLE = 'FAVORABLE', 'Favorable (procedente)'
        DESFAVORABLE = 'DESFAVORABLE', 'Desfavorable (no procedente)'

    # PROTECT: una solicitud con dictamen no se puede borrar
    solicitud = models.ForeignKey(Solicitud, on_delete=models.PROTECT, related_name='dictamenes')
    tipo = models.CharField(max_length=10, choices=Tipo.choices, default=Tipo.JURIDICO)
    resultado = models.CharField(max_length=12, choices=Resultado.choices)
    observaciones = models.TextField(blank=True)  # fundamento: escrituras, actas, requisitos legales
    fecha = models.DateField(default=timezone.localdate, editable=False)

    class Meta:
        ordering = ['-fecha', '-id']
        verbose_name = 'dictamen'
        verbose_name_plural = 'dictámenes'

    def __str__(self):
        return f'{self.get_tipo_display()} {self.get_resultado_display().lower()} · {self.solicitud}'

    def clean(self):
        if self.tipo == self.Tipo.TECNICO:
            raise ValidationError({'tipo': 'El dictamen técnico llega con la HU-2.3-01; por ahora solo se emite el jurídico.'})
        if self.solicitud_id and self.solicitud.estado != Solicitud.Estado.EN_DICTAMEN:
            raise ValidationError(
                f'Solo se dictaminan expedientes completos. La solicitud {self.solicitud.folio} '
                f'está "{self.solicitud.get_estado_display()}".'
            )
        if self.resultado == self.Resultado.DESFAVORABLE and not self.observaciones.strip():
            raise ValidationError({'observaciones': 'Un dictamen desfavorable debe explicar el motivo.'})

    def save(self, *args, **kwargs):
        nuevo = self._state.adding
        # atomic: o se guardan el dictamen Y el cambio de estado, o ninguno de los dos
        with transaction.atomic():
            super().save(*args, **kwargs)
            if nuevo:
                observaciones = f' Observaciones: {self.observaciones.strip()}' if self.observaciones.strip() else ''
                if self.resultado == self.Resultado.FAVORABLE:
                    self.solicitud.cambiar_estado(
                        Solicitud.Estado.JURIDICO_FAVORABLE,
                        f'La Unidad Jurídica emitió dictamen favorable.{observaciones}',
                    )
                else:
                    self.solicitud.cambiar_estado(
                        Solicitud.Estado.NO_FACTIBLE,
                        f'La Unidad Jurídica emitió dictamen desfavorable.{observaciones} Pasa al listado de no factibles.',
                    )


class Listado(models.Model):
    """HU-2.5-01 · Listado de una convocatoria (uno por convocatoria).
    Mientras se trabaja guarda el techo presupuestal y los montos capturados a mano (programas sin cálculo
    automático). Al aprobarse guarda la foto del listado definitivo (filas, comprometido y disponible), para que
    se vea igual aunque después cambien los datos. Antes vivía en el navegador del Comité (localStorage)."""

    convocatoria = models.OneToOneField(
        Convocatoria, on_delete=models.CASCADE, primary_key=True, related_name='listado'
    )
    techo = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    montos = models.JSONField(default=dict, blank=True)  # {id de solicitud: monto capturado}
    aprobado_el = models.DateField(null=True, blank=True)
    comprometido = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    disponible = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    filas = models.JSONField(default=list, blank=True)  # foto del listado definitivo

    def __str__(self):
        return f'Listado de {self.convocatoria}'

    @property
    def aprobado(self):
        return self.aprobado_el is not None

    def clean(self):
        if self.techo is not None and self.techo < 0:
            raise ValidationError({'techo': 'El techo presupuestal no puede ser negativo.'})
        if self.aprobado:
            if self.techo is None:
                raise ValidationError({'techo': 'Captura el techo presupuestal antes de aprobar el listado.'})
            # Suficiencia presupuestal: lo comprometido no puede pasar del techo
            if self.comprometido is not None and self.comprometido > self.techo:
                raise ValidationError(
                    {'comprometido': f'Lo aprobado (${self.comprometido:,.2f}) rebasa el techo presupuestal (${self.techo:,.2f}).'}
                )


# Cada programa llama distinto a su campo de superficie (igual que superficieSolicitada() del frontend)
CAMPOS_SUPERFICIE = ['superficie', 'superficieTotal', 'superficieConvocatoriaEstatal', 'superficiePredio']


def superficie_solicitada(solicitud):
    """Hectáreas que pidió la solicitud, o None si su programa no la captura."""
    for campo in CAMPOS_SUPERFICIE:
        try:
            ha = Decimal(str((solicitud.datos_programa or {}).get(campo)))
        except (InvalidOperation, ValueError):
            continue
        if ha > 0:
            return ha
    return None


class Contrato(models.Model):
    """HU-2.7-01 · Contrato de adhesión que estructura y valida la Unidad Jurídica (uno por solicitud).
    El PDF no se guarda: se arma con la plantilla (frontend) a partir de estos datos y los de la solicitud.
    Antes vivía en el navegador de Jurídico (localStorage)."""

    solicitud = models.OneToOneField(
        Solicitud, on_delete=models.CASCADE, primary_key=True, related_name='contrato'
    )
    superficie = models.DecimalField(max_digits=10, decimal_places=2)  # hectáreas aprobadas
    fundamento = models.TextField()
    generado_el = models.DateField(default=timezone.localdate)
    validado_el = models.DateField(null=True, blank=True)  # listo para formalización (HU-2.8-01)

    def __str__(self):
        return f'Contrato de {self.solicitud}'

    def clean(self):
        if self.solicitud.estado != Solicitud.Estado.BENEFICIARIO:
            raise ValidationError('Solo se estructura el contrato de personas beneficiarias (aprobadas por el Comité).')
        if self.superficie is None or self.superficie <= 0:
            raise ValidationError({'superficie': 'Captura la superficie aprobada en hectáreas (mayor que cero).'})
        maxima = superficie_solicitada(self.solicitud)
        if maxima is not None and self.superficie > maxima:
            raise ValidationError({'superficie': f'La superficie aprobada no puede ser mayor que la solicitada ({maxima:g} ha).'})
        if not (self.fundamento or '').strip():
            raise ValidationError({'fundamento': 'Escribe el fundamento legal aplicable.'})
