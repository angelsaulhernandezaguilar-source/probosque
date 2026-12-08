from rest_framework.routers import SimpleRouter

from .views import CierreViewSet, ComiteViewSet, PublicoViewSet, VerificacionFinalViewSet

router = SimpleRouter()
router.register('verificaciones-finales', VerificacionFinalViewSet, basename='verificaciones-finales')  # HU-5.2-01

router.register('comite', ComiteViewSet, basename='comite')  # cola de atención del Comité
router.register('cierres', CierreViewSet, basename='cierres')  # HU-5.1-01 y HU-5.3-01
router.register('publico', PublicoViewSet, basename='publico')  # HU-2.6-01 lista oficial

urlpatterns = router.urls
