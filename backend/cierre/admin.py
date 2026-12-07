from django.contrib import admin

from .models import EvidenciaVerificacion, VerificacionFinal


class EvidenciaVerificacionInline(admin.TabularInline):
    model = EvidenciaVerificacion
    extra = 0


@admin.register(VerificacionFinal)
class VerificacionFinalAdmin(admin.ModelAdmin):
    list_display = ['solicitud', 'fecha_visita', 'superficie_trabajada', 'porcentaje', 'resultado', 'monto_final']
    list_filter = ['resultado']
    readonly_fields = ['superficie_contratada', 'porcentaje', 'resultado', 'monto_final']
    inlines = [EvidenciaVerificacionInline]
