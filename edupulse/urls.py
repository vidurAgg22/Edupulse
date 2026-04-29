"""
edupulse/urls.py  –  Root URL Configuration
All requests are delegated to the core app's urls.py.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),        # Django built-in admin panel
    path('', include('core.urls')),         # All EduPulse routes
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Custom 403 handler
handler403 = 'core.views.error_403'

handler404 = 'core.views.error_404'
