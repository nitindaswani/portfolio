import os
from pathlib import Path
from urllib.parse import urlsplit

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parent.parent
environment = {**dotenv_values(BASE_DIR / ".env"), **os.environ}


def env_list(name, default=""):
    return [value.strip() for value in environment.get(name, default).split(",") if value.strip()]


DEBUG = environment.get("DJANGO_DEBUG", "1") == "1"
SECRET_KEY = environment.get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY in .env or the server environment.")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]" if DEBUG else "")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")
render_host = environment.get("RENDER_EXTERNAL_HOSTNAME", "")
if render_host:
    ALLOWED_HOSTS.append(render_host)
    CSRF_TRUSTED_ORIGINS.append(f"https://{render_host}")
SITE_URL = (environment.get("SITE_URL") or environment.get("RENDER_EXTERNAL_URL") or "").rstrip("/")
if not DEBUG and not ALLOWED_HOSTS:
    raise ImproperlyConfigured("Set DJANGO_ALLOWED_HOSTS in production.")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "core.middleware.ContentSecurityPolicyMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "portfolio_project.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
        "core.context.site",
    ]},
}]
WSGI_APPLICATION = "portfolio_project.wsgi.application"
ASGI_APPLICATION = "portfolio_project.asgi.application"

if DEBUG:
    database_url = environment.get("DATABASE_URL")
    if not database_url:
        raise ImproperlyConfigured("Set DATABASE_URL in .env for local PostgreSQL.")
else:
    database_url = environment.get("SUPABASE_DATABASE_URL", "")
    if urlsplit(database_url).scheme not in {"postgresql", "postgres"}:
        raise ImproperlyConfigured("Set SUPABASE_DATABASE_URL to a PostgreSQL connection string.")
database = dj_database_url.parse(database_url, conn_max_age=0)
if not DEBUG:
    if database.get("OPTIONS", {}).get("sslmode") != "verify-full":
        raise ImproperlyConfigured("Set sslmode=verify-full and configure a trusted PostgreSQL CA.")
DATABASES = {"default": database}

redis_url = environment.get("REDIS_URL")
CACHES = {"default": (
    {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": redis_url,
        "OPTIONS": {"socket_timeout": 1, "socket_connect_timeout": 1},
    }
    if redis_url else {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
)}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{name}"}
    for name in (
        "UserAttributeSimilarityValidator", "MinimumLengthValidator",
        "CommonPasswordValidator", "NumericPasswordValidator",
    )
]
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": (
        "django.contrib.staticfiles.storage.StaticFilesStorage" if DEBUG
        else "whitenoise.storage.CompressedManifestStaticFilesStorage"
    )},
}
MEDIA_URL = environment.get("MEDIA_URL", "/media/")
MEDIA_ROOT = Path(environment.get("MEDIA_ROOT", BASE_DIR / "media"))

SECURE_SSL_REDIRECT = not DEBUG
SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_HSTS_SECONDS = int(environment.get("DJANGO_HSTS_SECONDS", "0"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = environment.get("DJANGO_HSTS_INCLUDE_SUBDOMAINS") == "1"
SECURE_HSTS_PRELOAD = environment.get("DJANGO_HSTS_PRELOAD") == "1"
if environment.get("DJANGO_TRUST_HTTPS_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
WHITENOISE_USE_FINDERS = DEBUG

ASK_NITIN_URL = environment.get("ASK_NITIN_URL", "")
ASK_NITIN_TOKEN = environment.get("ASK_NITIN_TOKEN", "")
ASK_VISITOR_LIMIT = int(environment.get("ASK_VISITOR_LIMIT", "20"))
TRUSTED_PROXY_IPS = env_list("DJANGO_TRUSTED_PROXY_IPS")
TRUST_RENDER_EDGE = not DEBUG and environment.get("RENDER") == "true"
FORMSPREE_FORM_ID = environment.get("FORMSPREE_FORM_ID", "")
CSRF_FAILURE_VIEW = "core.views.csrf_failure"

if not DEBUG and (ASK_NITIN_URL or FORMSPREE_FORM_ID) and not redis_url:
    raise ImproperlyConfigured("Set REDIS_URL for shared production request limits.")
