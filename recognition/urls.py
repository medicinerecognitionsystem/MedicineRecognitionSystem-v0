from django.urls import path

from . import views

app_name = "recognition"

urlpatterns = [
    path("", views.landing_page, name="home"),
    path("health", views.health_check, name="health"),
    path("api/upload", views.upload_medicine_image, name="upload"),
    path("favicon.ico", views.favicon, name="favicon"),
]
