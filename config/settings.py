"""
Django settings for the Medicine Recognition System.

Generated for Django 5.2 (LTS).
"""

import mimetypes
import os
import secrets
from pathlib import Path

# Build paths inside the project like this: BASE_DIR / "subdir".
BASE_DIR = Path(__file__).resolve().parent.parent

#####################################################################################################################
# Core settings

# Set DJANGO_DEBUG=1 for local development. The default is off, so a
# deployment that sets nothing serves no tracebacks; it used to be on, which
# meant one forgotten environment variable published the source, the settings
# and the SQL of every failing request.
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"

# The signing key. Set DJANGO_SECRET_KEY in any deployment you want sessions
# and password-reset links to survive a restart.
#
# The fallback used to be a fixed "django-insecure-..." literal committed to
# the repository, so a deployment that forgot the variable came up signing
# session cookies with a key anyone could read here. The fallback is now
# generated per process, which removes that entirely rather than warning about
# it: there is no longer a key to know.
#
# The obvious alternative - raising when the variable is unset - was not taken.
# It would mean a fresh clone could not run its own tests or apply its own
# migrations without first inventing a key, and it protects against a weaker
# thing: a random key is already safe, it just does not persist. What does not
# persist is logged below rather than left to be discovered.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(50)
SECRET_KEY_IS_EPHEMERAL = "DJANGO_SECRET_KEY" not in os.environ

# Hosts allowed to serve the app. Add your cloud hostname either here or via
# the DJANGO_ALLOWED_HOSTS env var (comma-separated), e.g.
#   DJANGO_ALLOWED_HOSTS=medicine-recognition.onrender.com
# 0.0.0.0 is a bind address, not a host header any client sends, so it was
# removed rather than kept as a harmless entry that suggests otherwise.
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
ALLOWED_HOSTS += [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",")
    if h.strip()
]

# Origins trusted for CSRF-protected POSTs. The upload endpoint is a POST, so a
# deployed hostname MUST appear here (with its scheme) or uploads return 403.
CSRF_TRUSTED_ORIGINS = [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]
CSRF_TRUSTED_ORIGINS += [
    o.strip()
    for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if o.strip()
]

# Most managed platforms terminate TLS at a proxy and forward this header.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# HTTPS hardening, applied only to real deployments. If your host serves plain
# HTTP (some free tiers do while you're still testing), set DJANGO_SECURE_SSL=0
# or you'll be redirected to an https:// URL that doesn't answer.
SECURE_SSL = not DEBUG and os.environ.get("DJANGO_SECURE_SSL", "1") == "1"

if SECURE_SSL:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000  # 1 year
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

#####################################################################################################################
# Application definition

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "recognition",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # WhiteNoise serves /static/ when DEBUG=0, so the app doesn't need a
    # separate web server in front of it on a free-tier host. It is optional:
    # if the package isn't installed the app still runs (with DEBUG=1).
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# In DEBUG the staticfiles app serves /static/ directly, so WhiteNoise is only
# wired up for real deployments. Remember to run `manage.py collectstatic`
# before starting with DEBUG=0 - the manifest storage below requires it.
if not DEBUG:
    try:
        import whitenoise  # noqa: F401

        MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
        STORAGES = {
            "default": {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
            },
            "staticfiles": {
                "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
            },
        }
    except ImportError:
        pass

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Undoes the DEBUG-derived hardening that a test client cannot satisfy; the
# reasoning is in that module.
TEST_RUNNER = "config.test_runner.MrsTestRunner"

#####################################################################################################################
# Medicine Recognition System paths
#
# All application data lives under MRS/ so the layout matches the original project.

MRS_DIR = BASE_DIR / "MRS"

MRS_DATABASE_DIR = MRS_DIR / "database"       # SQLite DB + NDC generic-name list
MRS_MODEL_DIR = MRS_DIR / "model"             # EasyOCR .pth weights
MRS_CACHE_DIR = MRS_DIR / "cache"             # cached OCR results (.ocr)
LOGS_DIR = BASE_DIR / "logs"

# MRS_TEMP_DIR is gone. The request path used to write the decoded image to
# MRS/temp purely so it could be read back and hashed; the hash is taken from
# the uploaded bytes now, nothing else ever read the file, and nothing deleted
# it either, so the directory only ever grew.

# Path to the newline-separated list of NDC generic drug names.
NDC_DATABASE_PATH = MRS_DATABASE_DIR / "ndc_generic-names.txt"

# Image processor tuning (see recognition/../utils/image_processor.py)
OCR_MIN_CONFIDENCE = 25.00
OCR_MIN_TEXT_LENGTH = 3
OCR_LANGUAGES = ["en"]
OCR_USE_GPU = False

# Drug matcher tuning (see utils/helper/drug_matcher.py)
DRUG_MATCH_THRESHOLD = 85

# FDA API timeout, in seconds.
FDA_API_TIMEOUT = 10

# Largest photograph accepted, in bytes. Django's two upload settings below
# decide memory versus disk and exclude file fields respectively, so this is
# the only actual cap on what one request can ask the server to decode.
MAX_UPLOAD_BYTES = int(os.environ.get("MRS_MAX_UPLOAD_BYTES", 10 * 1024 * 1024))

#####################################################################################################################
# Database

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": MRS_DATABASE_DIR / "db.sqlite3",
        "OPTIONS": {
            "timeout": 20,
        },
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

#####################################################################################################################
# Password validation

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

#####################################################################################################################
# Internationalization

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

#####################################################################################################################
# Static files (CSS, favicon) and uploaded media

# Windows can have another type registered for .js, and a browser refuses to run
# a module that does not arrive as JavaScript.
mimetypes.add_type("text/javascript", ".js")
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

# Processed medicine images are kept in MRS/media and served at /media/ in DEBUG.
MEDIA_URL = "media/"
MEDIA_ROOT = MRS_DIR / "media"

# Keep uploads on disk rather than in memory so large photos don't blow up RAM.
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024   # 5 MB
DATA_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024  # 20 MB

#####################################################################################################################
# Logging
#
# Mirrors the original setup: rotating file handler at logs/application.log
# (5 MB per file, 3 backups) plus console output.

LOGS_DIR.mkdir(parents=True, exist_ok=True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
    },
    "handlers": {
        "file": {
            "level": "INFO",
            "class": "logging.handlers.RotatingFileHandler",
            "filename": LOGS_DIR / "application.log",
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 3,
            "formatter": "standard",
            "encoding": "utf-8",
        },
        "console": {
            "level": "INFO",
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
    },
    "loggers": {
        "recognition": {
            "handlers": ["file", "console"],
            "level": "INFO",
            "propagate": False,
        },
        "utils": {
            "handlers": ["file", "console"],
            "level": "INFO",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["file", "console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}
