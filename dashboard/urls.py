from django.urls import path
from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("api/dashboard/", views.api_dashboard, name="api_dashboard"),
    path("api/version/", views.api_version, name="api_version"),
    path("api/upload/", views.api_upload, name="api_upload"),
    path("api/sample/", views.api_sample, name="api_sample"),
    path("api/clear/", views.api_clear, name="api_clear"),
]
