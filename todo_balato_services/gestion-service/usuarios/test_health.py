from unittest.mock import patch

from django.db import DatabaseError
from rest_framework.test import APITestCase


class GestionHealthTests(APITestCase):
    def test_health_publico_sin_datos_privados(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"status": "ok", "service": "gestion-service"})

    def test_health_db_ok(self):
        r = self.client.get("/api/health/db")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(
            r.json(),
            {"status": "ok", "service": "gestion-service", "database": "ok"},
        )

    @patch("usuarios.health_views.connection.cursor")
    def test_health_db_error_devuelve_503_sin_filtrar_secretos(self, mock_cursor):
        mock_cursor.side_effect = DatabaseError("postgres://user:CLAVE_SECRETA@host/db")
        r = self.client.get("/api/health/db")
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()["error"]["codigo"], "servicio_no_disponible")
        self.assertNotIn("CLAVE_SECRETA", r.content.decode())
