from django.test import override_settings
from rest_framework.test import APISimpleTestCase


@override_settings(CATALOGO_SERVICIO_TOKEN="TOKEN_INTERNO_PRUEBA_999")
class InternoHealthTests(APISimpleTestCase):
    def test_sin_token_rechaza(self):
        r = self.client.get("/api/interno/health")
        self.assertIn(r.status_code, (401, 403))
        self.assertNotIn("TOKEN_INTERNO_PRUEBA_999", r.content.decode())

    def test_token_incorrecto_rechaza(self):
        r = self.client.get(
            "/api/interno/health", HTTP_X_SERVICE_TOKEN="otro-token"
        )
        self.assertEqual(r.status_code, 403)
        self.assertNotIn("TOKEN_INTERNO_PRUEBA_999", r.content.decode())

    def test_token_valido_responde_ok_sin_exponer_secreto(self):
        r = self.client.get(
            "/api/interno/health",
            HTTP_X_SERVICE_TOKEN="TOKEN_INTERNO_PRUEBA_999",
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(
            r.json(),
            {"status": "ok", "service": "catalogo-service", "canal": "interno"},
        )
        self.assertNotIn("TOKEN_INTERNO_PRUEBA_999", r.content.decode())
