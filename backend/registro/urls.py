# El router crea las rutas de cada ViewSet:
#   /api/convocatorias/       GET (lista)  y POST (crear)
#   /api/convocatorias/<id>/  GET (una)    y PATCH (modificar)
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    ConvocatoriaViewSet,
    DocumentoViewSet,
    ProgramaViewSet,
    SolicitudViewSet,
    ingresar_beneficiario,
    registrar_beneficiario,
)

router = DefaultRouter()
router.register('programas', ProgramaViewSet)
router.register('convocatorias', ConvocatoriaViewSet)
router.register('solicitudes', SolicitudViewSet)
router.register('documentos', DocumentoViewSet)

urlpatterns = [
    path('cuentas/beneficiarios/registrar/', registrar_beneficiario),
    path('cuentas/beneficiarios/ingresar/', ingresar_beneficiario),
] + router.urls
