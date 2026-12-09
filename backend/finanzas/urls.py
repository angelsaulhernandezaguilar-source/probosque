# SimpleRouter (y no DefaultRouter) para no duplicar la página raíz /api/, que ya la pone registro.
from rest_framework.routers import SimpleRouter

from .views import MinistracionViewSet, ReintegroViewSet, SancionViewSet

router = SimpleRouter()
router.register('ministraciones', MinistracionViewSet)  # HU-4.1-01 a 4.1-04
router.register('reintegros', ReintegroViewSet)          # HU-4.2-01 y 4.2-02 (/api/reintegros/mios/)

router.register('sanciones', SancionViewSet)            # N9 · RO 8.1.9 suspensión y baja

urlpatterns = router.urls
