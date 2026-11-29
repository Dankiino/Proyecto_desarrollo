import logging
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
        return Response({"status": "ok", "service": "gestion-service"})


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
            logger.warning("Healthcheck BD de gestion-service falló.")
            return Response(
                {
                    "error": {
                        "codigo": "servicio_no_disponible",
                        "mensaje": "La base de datos de Gestión no está disponible.",
                    }
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(
            {"status": "ok", "service": "gestion-service", "database": "ok"}
        )
