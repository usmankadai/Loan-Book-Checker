"""Settings. Anything secret or different per environment comes from environment variables."""

import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.environ.get("DEBUG", "1") == "1"

SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-not-secret" if DEBUG else "")
if not SECRET_KEY:
    raise ImproperlyConfigured("Set SECRET_KEY when DEBUG=0.")

ALLOWED_HOSTS = [h for h in os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",") if o]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "loans",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Every page needs a signed-in user, unless its view is marked login_not_required
    # (Django's sign-in page is). Safer than remembering @login_required on each new view.
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "loans.context_processors.navigation",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Where the admin is served. Set ADMIN_URL on the host to an address that is hard to guess.
# This only keeps bots that scan for /admin/ away: the admin's own login still protects it.
# It is read from the environment because the repository is public.
ADMIN_URL = os.environ.get("ADMIN_URL", "admin/")
if not ADMIN_URL.endswith("/") or ADMIN_URL.startswith("/"):
    raise ImproperlyConfigured('ADMIN_URL must look like "some-path/": no leading slash, one at the end.')

# Django's own sign-in. There is no sign-up: users are created in the admin.
LOGIN_URL = "sign_in"
LOGIN_REDIRECT_URL = "check_file"
LOGOUT_REDIRECT_URL = "sign_in"

# SQLite on your machine, Postgres in Docker (set through DATABASE_URL).
DATABASES = {"default": dj_database_url.config(default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}")}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{name}"}
    for name in ("MinimumLengthValidator", "CommonPasswordValidator", "NumericPasswordValidator")
]

LANGUAGE_CODE = "en-gb"
TIME_ZONE = "Europe/London"
USE_TZ = True

# HTTPS. On in production (DEBUG=0) unless HTTPS=0, which is only for running the
# production image on your own machine over plain http (compose.yaml does this).
HTTPS = os.environ.get("HTTPS", "0" if DEBUG else "1") == "1"
if HTTPS:
    SECURE_SSL_REDIRECT = True  # send http visitors to https
    SESSION_COOKIE_SECURE = True  # never send the sign-in cookie over http
    CSRF_COOKIE_SECURE = True
    # Tell browsers to use https only. One hour to start: a mistake here locks visitors
    # out until it expires. Raise HSTS_SECONDS once https is known to work.
    SECURE_HSTS_SECONDS = int(os.environ.get("HSTS_SECONDS", "3600"))
    # Covers only subdomains of the host the app is served on, such as www.<that host>.
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    # Hosting platforms end https at their proxy and pass the request on over http,
    # saying so in this header. Without it, the redirect above would loop forever.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Checks from `manage.py check --deploy` that I decided not to follow, and why.
SILENCED_SYSTEM_CHECKS = [
    # HSTS preload puts a domain on a list built into browsers. It needs a domain I own
    # and a year-long commitment that is hard to undo. It does not fit a demo served on a
    # hosting platform's address. Revisit if this moves to its own domain.
    "security.W021",
]

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
