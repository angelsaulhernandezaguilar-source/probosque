from django.contrib import admin

from .models import Certificado, Cierre, VerificacionFinal


@admin.register(VerificacionFinal)
class VerificacionFinalAdmin(admin.ModelAdmin):
    list_display = ['solicitud', 'fecha', 'resultado', 'firmante', 'firmada_el']
    list_filter = ['resultado']
    readonly_fields = ['firmada_el', 'sello']


@admin.register(Cierre)
class CierreAdmin(admin.ModelAdmin):
    list_display = ['solicitud', 'resultado', 'cerrado_el', 'padron_enviado_el']
    list_filter = ['resultado']


@admin.register(Certificado)
class CertificadoAdmin(admin.ModelAdmin):
    list_display = ['numero', 'solicitud', 'generado_el', 'firmado_el', 'enviado_el']
