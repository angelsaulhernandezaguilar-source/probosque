from django.contrib import admin

from .models import CierreExpediente, EvidenciaVerificacion, RevisionComite, VerificacionFinal


class EvidenciaVerificacionInline(admin.TabularInline):
    model = EvidenciaVerificacion
    extra = 0


@admin.register(VerificacionFinal)
class VerificacionFinalAdmin(admin.ModelAdmin):
    list_display = ['solicitud', 'fecha_visita', 'superficie_trabajada', 'porcentaje', 'resultado', 'monto_final']
    list_filter = ['resultado']
    readonly_fields = ['superficie_contratada', 'porcentaje', 'resultado', 'monto_final']
    inlines = [EvidenciaVerificacionInline]


@admin.register(RevisionComite)
class RevisionComiteAdmin(admin.ModelAdmin):
    list_display = ('solicitud', 'miembro', 'asignada_el', 'voto', 'revisada_el')
    list_filter = ('miembro', 'voto')


@admin.register(CierreExpediente)
class CierreExpedienteAdmin(admin.ModelAdmin):
    list_display = ('solicitud', 'cerrado_el', 'acuerdo')
