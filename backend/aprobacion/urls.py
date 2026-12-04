# SimpleRouter (y no DefaultRouter) para no duplicar la página raíz /api/, que ya la pone registro.
from rest_framework.routers import SimpleRouter

from .views import ContratoViewSet, DictamenViewSet, ExpedienteViewSet, ListadoViewSet

router = SimpleRouter()
router.register('expedientes', ExpedienteViewSet)   # /api/expedientes/<id>/aceptar/ y /rechazar/
router.register('dictamenes', DictamenViewSet)      # /api/dictamenes/
router.register('listados', ListadoViewSet, basename='listados')  # /api/listados/aprobar/ y /reabrir/
router.register('contratos', ContratoViewSet, basename='contratos')  # /api/contratos/generar/ y /validar/

urlpatterns = router.urls
