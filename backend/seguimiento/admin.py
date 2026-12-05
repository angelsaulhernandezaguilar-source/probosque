from django.contrib import admin

from .models import Inspeccion, Reporte, SoporteReporte, ValePlanta


class SoporteEnLinea(admin.TabularInline):
    model = SoporteReporte
    extra = 0


@admin.register(Reporte)
class ReporteAdmin(admin.ModelAdmin):
    list_display = ['solicitud', 'tipo', 'periodo', 'enviado_el']
    list_filter = ['tipo']
    search_fields = ['solicitud__folio']
    inlines = [SoporteEnLinea]


@admin.register(Inspeccion)
class InspeccionAdmin(admin.ModelAdmin):
    list_display = ['solicitud', 'modalidad', 'obligacion', 'fecha', 'resultado']
    list_filter = ['modalidad', 'obligacion', 'resultado']
    search_fields = ['solicitud__folio']


@admin.register(ValePlanta)
class ValePlantaAdmin(admin.ModelAdmin):
    list_display = ['numero', 'solicitud', 'cantidad', 'emitido_el', 'entregado_el']
    search_fields = ['numero', 'solicitud__folio']
