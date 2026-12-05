from django.contrib import admin

from .models import Ministracion, Reintegro, SoporteMinistracion, SoporteReintegro


class SoporteMinistracionEnLinea(admin.TabularInline):
    model = SoporteMinistracion
    extra = 0


@admin.register(Ministracion)
class MinistracionAdmin(admin.ModelAdmin):
    list_display = ['solicitud', 'numero', 'de_total', 'monto', 'estado', 'pagada_el', 'notificada_el']
    list_filter = ['estado', 'forma_pago']
    search_fields = ['solicitud__folio', 'solicitud__folio_proyecto', 'referencia']
    inlines = [SoporteMinistracionEnLinea]


class SoporteReintegroEnLinea(admin.TabularInline):
    model = SoporteReintegro
    extra = 0


@admin.register(Reintegro)
class ReintegroAdmin(admin.ModelAdmin):
    # Por ahora el bloqueo se quita aquí (desmarcar "bloqueo") cuando la persona compruebe la devolución
    list_display = ['solicitud', 'causa', 'importe', 'notificado_el', 'bloqueo']
    list_filter = ['causa', 'bloqueo']
    search_fields = ['solicitud__folio', 'solicitud__folio_proyecto']
    inlines = [SoporteReintegroEnLinea]
