import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

def _lista_env(nombre, defecto=""):
    valor = os.getenv(nombre, defecto)
    return [item.strip() for item in valor.split(",") if item.strip()]


SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.getenv("DJANGO_DEBUG", "False") == "True"
ALLOWED_HOSTS = _lista_env("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")
_render_host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
if _render_host and _render_host not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(_render_host)

INSTALLED_APPS = [
    "corsheaders",
    "rest_framework",
    "productos",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

CORS_ALLOWED_ORIGINS = _lista_env(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173" if DEBUG else "",
)

ROOT_URLCONF = "catalogo.urls"
WSGI_APPLICATION = "catalogo.wsgi.application"

# MongoDB es la única base de este servicio; no se usa el ORM de Django.
DATABASES = {}
CATALOGO_MONGO_URI = os.getenv("CATALOGO_MONGO_URI", "")
CATALOGO_DB_NAME = os.getenv("CATALOGO_DB_NAME", "catalogo_db")
CATALOGO_RESERVAS_COLLECTION = os.getenv("CATALOGO_RESERVAS_COLLECTION", "reservas")
CATALOGO_SERVICIO_TOKEN = os.getenv("CATALOGO_SERVICIO_TOKEN", "")

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "productos.errors.manejador_excepciones",
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"pymongo": {"level": "WARNING"}},
}

LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_TZ = True

# Endurecimiento HTTPS en producción (detrás de proxy TLS como Render)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
if not DEBUG:
    SECURE_SSL_REDIRECT = os.getenv("DJANGO_SECURE_SSL_REDIRECT", "False") == "True"
