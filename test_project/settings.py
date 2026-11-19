"""
Minimal settings so the customer_service module can run and be tested locally.
Only the customer_service/ folder is meant to be copied into the Levida Portal.
"""
from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent

# Local development only. The Portal supplies its own secret key and settings.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "local-dev-only-not-for-production")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "customer_service",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Strict Content-Security-Policy, matching the Portal rule: no inline script/style, no CDNs.
    "customer_service.middleware.ContentSecurityPolicyMiddleware",
]

ROOT_URLCONF = "test_project.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "test_project" / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "test_project.wsgi.application"

# SQLite locally. The Portal runs MySQL/Percona 8.4 (see KNOWN_LIMITATIONS.md).
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "en-ca"
TIME_ZONE = "America/Toronto"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Uploaded evidence. TODO-PORTAL: the company backend decides real storage.
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/media/"  # Not served publicly; files go through a permission-checked view.

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "customer_service:home"
LOGOUT_REDIRECT_URL = "login"

# Allow evidence uploads up to the module limit (20 MB per file).
DATA_UPLOAD_MAX_MEMORY_SIZE = 25 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
