"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path('admin/', admin.site.urls),
    # Documentación: schema/ es el JSON de OpenAPI y docs/ la página de Swagger que lo dibuja
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='docs'),
    # Módulo 1: convocatoria y registro
    path('api/', include('registro.urls')),
    # Módulo 2: aprobación
    path('api/', include('aprobacion.urls')),
    # Módulo 3: seguimiento
    path('api/', include('seguimiento.urls')),
    # Módulo 4: finanzas
    path('api/', include('finanzas.urls')),
    # Módulo 5: cierre
    path('api/', include('cierre.urls')),
]

# Solo en desarrollo: Django sirve los archivos subidos (carpeta media/)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
