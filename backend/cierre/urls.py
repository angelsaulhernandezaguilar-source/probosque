# SimpleRouter (y no DefaultRouter) para no duplicar la página raíz /api/, que ya la pone registro.
from rest_framework.routers import SimpleRouter

from .views import CertificadoViewSet, CierreViewSet, VerificacionFinalViewSet

router = SimpleRouter()
router.register('verificaciones-finales', VerificacionFinalViewSet, basename='verificaciones-finales')  # HU-5.2-01
router.register('cierres', CierreViewSet, basename='cierres')              # HU-5.1-01 y HU-5.3-01
router.register('certificados', CertificadoViewSet, basename='certificados')  # HU-5.4-01 y HU-5.5-01

urlpatterns = router.urls
