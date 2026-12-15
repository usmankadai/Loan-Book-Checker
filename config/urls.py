from django.contrib import admin
from django.urls import path

from loans import views

urlpatterns = [
    path("", views.check_file, name="check_file"),
    path("imports/<int:pk>/", views.import_detail, name="import_detail"),
    path("imports/<int:pk>/summary/", views.summary, name="summary"),
    path("summary/", views.latest_summary, name="latest_summary"),
    path("issues/<int:pk>/correct/", views.correct_issue, name="correct_issue"),
    path("issues/<int:pk>/accept/", views.accept_issue, name="accept_issue"),
    path("admin/", admin.site.urls),
]
