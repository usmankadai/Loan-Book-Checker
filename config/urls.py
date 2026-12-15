from django.contrib import admin
from django.urls import path

from loans import views

urlpatterns = [
    path("", views.check_file, name="check_file"),
    path("admin/", admin.site.urls),
]
