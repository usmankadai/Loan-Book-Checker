from django.conf import settings
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from loans import views

urlpatterns = [
    path("", views.check_file, name="check_file"),
    path("sign-in/", auth_views.LoginView.as_view(template_name="loans/sign_in.html"), name="sign_in"),
    path("sign-out/", auth_views.LogoutView.as_view(), name="sign_out"),
    path("history/", views.latest_history, name="latest_history"),
    path("imports/<int:pk>/history/", views.history, name="history"),
    path("imports/<int:pk>/", views.import_detail, name="import_detail"),
    path("imports/<int:pk>/summary/", views.summary, name="summary"),
    path("summary/", views.latest_summary, name="latest_summary"),
    path("issues/<int:pk>/correct/", views.correct_issue, name="correct_issue"),
    path("issues/<int:pk>/accept/", views.accept_issue, name="accept_issue"),
    path(settings.ADMIN_URL, admin.site.urls),  # "admin/" unless ADMIN_URL is set
]
