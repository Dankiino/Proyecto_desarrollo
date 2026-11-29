import logging
import requests
from django.conf import settings
from django.db import DatabaseError, connection
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class HealthView(APIView):
    """GET /api/health — estado público básico sin datos sensibles."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"status": "ok", "service": "comercio-service"})


class DbHealthView(APIView):
    """GET /api/health/db — comprueba conectividad a PostgreSQL sin exponer credenciales."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except DatabaseError:
            logger.warning("Healthcheck BD de comercio-service falló.")
            return Response(
                {
                    "error": {
                        "codigo": "servicio_no_disponible",
                        "mensaje": "La base de datos de Comercio no está disponible.",
                    }
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(
            {"status": "ok", "service": "comercio-service", "database": "ok"}
        )


class CatalogoInternoHealthView(APIView):
    """GET /api/health/catalogo — valida la comunicación privada Comercio -> Catálogo."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        token = getattr(settings, "CATALOGO_SERVICIO_TOKEN", "")
        if not token:
            return Response(
                {
                    "error": {
                        "codigo": "servicio_no_disponible",
                        "mensaje": "La comunicación privada con Catálogo no está configurada.",
                    }
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        base_url = settings.CATALOGO_API_URL.rstrip("/")
        url = f"{base_url}/interno/health"
        try:
            respuesta = requests.get(
                url,
                headers={"X-Service-Token": token},
                timeout=5,
            )
        except requests.RequestException:
            logger.warning("Healthcheck privado Comercio -> Catálogo falló por conexión.")
            return Response(
                {
                    "error": {
                        "codigo": "servicio_no_disponible",
                        "mensaje": "No se pudo conectar con Catálogo por el canal privado.",
                    }
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if respuesta.status_code != 200:
            logger.warning(
                "Healthcheck privado Comercio -> Catálogo devolvió estado %s.",
                respuesta.status_code,
            )
            return Response(
                {
                    "error": {
                        "codigo": "servicio_no_disponible",
                        "mensaje": "Catálogo rechazó o no respondió al canal privado.",
                    }
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            {
                "status": "ok",
                "service": "comercio-service",
                "catalogo_interno": "ok",
            }
        )
