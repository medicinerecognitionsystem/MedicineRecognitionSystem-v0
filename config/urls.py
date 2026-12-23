"""
URL configuration for the Medicine Recognition System.

    /                 landing page with the image drop zone
    /favicon.ico      blue-pill favicon
    /health           health-check endpoint
    /api/upload       POST a medicine photo, get its information back
    /admin/           Django admin (browse the cached medicine table)
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("recognition.urls")),
]

if settings.DEBUG:
    # runserver serves static files on its own, but wiring them into the
    # URLconf keeps /static/ and /media/ working under any WSGI runner.
    urlpatterns += staticfiles_urlpatterns()
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
