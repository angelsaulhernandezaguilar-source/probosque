from rest_framework.routers import SimpleRouter

from .views import VerificacionFinalViewSet

router = SimpleRouter()
router.register('verificaciones-finales', VerificacionFinalViewSet, basename='verificaciones-finales')  # HU-5.2-01

urlpatterns = router.urls
