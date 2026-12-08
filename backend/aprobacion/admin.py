from django.contrib import admin

from .models import Contrato, Dictamen, Listado, Priorizacion


@admin.register(Dictamen)
class DictamenAdmin(admin.ModelAdmin):
    list_display = ['solicitud', 'tipo', 'resultado', 'fecha']
    list_filter = ['tipo', 'resultado']
    search_fields = ['solicitud__folio']


@admin.register(Listado)
class ListadoAdmin(admin.ModelAdmin):
    list_display = ['convocatoria', 'techo', 'comprometido', 'disponible', 'aprobado_el']


@admin.register(Contrato)
class ContratoAdmin(admin.ModelAdmin):
    list_display = ['solicitud', 'superficie', 'generado_el', 'validado_el']


@admin.register(Priorizacion)
class PriorizacionAdmin(admin.ModelAdmin):
    list_display = ['solicitud', 'puntaje', 'evaluada_el']
