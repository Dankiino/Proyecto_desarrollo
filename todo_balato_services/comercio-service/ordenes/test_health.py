from unittest.mock import MagicMock, patch

import requests
from django.db import DatabaseError
from django.test import override_settings
from rest_framework.test import APITestCase


class ComercioHealthTests(APITestCase):
    def test_health_publico_sin_datos_privados(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"status": "ok", "service": "comercio-service"})

    def test_health_db_ok(self):
        r = self.client.get("/api/health/db")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(
            r.json(),
            {"status": "ok", "service": "comercio-service", "database": "ok"},
        )

    @patch("ordenes.health_views.connection.cursor")
    def test_health_db_error_devuelve_503_sin_filtrar_secretos(self, mock_cursor):
        mock_cursor.side_effect = DatabaseError("postgres://user:CLAVE_SECRETA@host/db")
        r = self.client.get("/api/health/db")
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()["error"]["codigo"], "servicio_no_disponible")
        self.assertNotIn("CLAVE_SECRETA", r.content.decode())

    @override_settings(CATALOGO_SERVICIO_TOKEN="")
    def test_health_catalogo_sin_token_devuelve_503(self):
        r = self.client.get("/api/health/catalogo")
        self.assertEqual(r.status_code, 503)

    @override_settings(
        CATALOGO_API_URL="https://catalogo.interno.test/api",
        CATALOGO_SERVICIO_TOKEN="TOKEN_SECRETO_INTERNO_123",
    )
    @patch("ordenes.health_views.requests.get")
    def test_health_catalogo_privado_ok_sin_filtrar_token(self, mock_get):
        resp = MagicMock(status_code=200)
        mock_get.return_value = resp

        r = self.client.get("/api/health/catalogo")

        self.assertEqual(r.status_code, 200)
        self.assertEqual(
            r.json(),
            {
                "status": "ok",
                "service": "comercio-service",
                "catalogo_interno": "ok",
            },
        )
        mock_get.assert_called_once_with(
            "https://catalogo.interno.test/api/interno/health",
            headers={"X-Service-Token": "TOKEN_SECRETO_INTERNO_123"},
            timeout=5,
        )
        self.assertNotIn("TOKEN_SECRETO_INTERNO_123", r.content.decode())

    @override_settings(
        CATALOGO_API_URL="https://catalogo.interno.test/api",
        CATALOGO_SERVICIO_TOKEN="TOKEN_SECRETO_INTERNO_123",
    )
    @patch("ordenes.health_views.requests.get")
    def test_health_catalogo_error_conexion_devuelve_503_sin_filtrar_token(self, mock_get):
        mock_get.side_effect = requests.ConnectionError("TOKEN_SECRETO_INTERNO_123")
        r = self.client.get("/api/health/catalogo")
        self.assertEqual(r.status_code, 503)
        self.assertNotIn("TOKEN_SECRETO_INTERNO_123", r.content.decode())
