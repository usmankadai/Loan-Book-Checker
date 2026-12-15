from django.contrib import admin
from django.urls import path

from loans import views

urlpatterns = [
    path("", views.check_file, name="check_file"),
    path("imports/<int:pk>/", views.import_detail, name="import_detail"),
    path("admin/", admin.site.urls),
]
