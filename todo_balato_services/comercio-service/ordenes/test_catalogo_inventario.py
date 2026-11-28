from unittest.mock import Mock, patch
from uuid import uuid4

import requests
from django.test import SimpleTestCase, override_settings

from .catalogo_client import (
    CatalogoError,
    CatalogoNoDisponibleError,
    PermisoInventarioDenegadoError,
    ReservaNoEncontradaError,
    RespuestaCatalogoInvalidaError,
    SolicitudInventarioInvalidaError,
    _solicitar_inventario,
)
from .inventario import (
    LineaReserva,
    OrdenReserva,
    _datos_reserva,
)


@override_settings(
    CATALOGO_API_URL="http://catalogo-prueba/api",
    CATALOGO_SERVICE_TOKEN="token-de-prueba",
)
class CatalogoInventarioTests(SimpleTestCase):

    @patch("ordenes.catalogo_client.requests.request")
    def test_respuesta_exitosa(self, mock_request):
        mock_request.return_value.status_code = 200

        respuesta = _solicitar_inventario(
            "POST",
            "inventario/prueba",
            {"orden_id": "orden-123"},
        )

        self.assertEqual(respuesta.status_code, 200)

        mock_request.assert_called_once_with(
            method="POST",
            url="http://catalogo-prueba/api/inventario/prueba",
            json={"orden_id": "orden-123"},
            headers={
                "Authorization": "Bearer token-de-prueba",
                "Accept": "application/json",
            },
            timeout=5,
            allow_redirects=False,
        )

    @patch("ordenes.catalogo_client.requests.request")
    def test_solicitud_invalida(self, mock_request):
        mock_request.return_value.status_code = 400

        with self.assertRaises(SolicitudInventarioInvalidaError):
            _solicitar_inventario("POST", "inventario/prueba")

    @patch("ordenes.catalogo_client.requests.request")
    def test_permiso_denegado(self, mock_request):
        for codigo in (401, 403):
            with self.subTest(codigo=codigo):
                mock_request.return_value.status_code = codigo

                with self.assertRaises(PermisoInventarioDenegadoError):
                    _solicitar_inventario("POST", "inventario/prueba")

    @patch("ordenes.catalogo_client.requests.request")
    def test_servicio_no_disponible(self, mock_request):
        mock_request.return_value.status_code = 503

        with self.assertRaises(CatalogoNoDisponibleError):
            _solicitar_inventario("POST", "inventario/prueba")

    @patch("ordenes.catalogo_client.requests.request")
    def test_timeout(self, mock_request):
        mock_request.side_effect = requests.Timeout()

        with self.assertRaises(CatalogoNoDisponibleError):
            _solicitar_inventario("POST", "inventario/prueba")

    @override_settings(CATALOGO_SERVICE_TOKEN="")
    @patch("ordenes.catalogo_client.requests.request")
    def test_credencial_no_configurada(self, mock_request):
        with self.assertRaises(PermisoInventarioDenegadoError):
            _solicitar_inventario("POST", "inventario/prueba")

        mock_request.assert_not_called()
class DatosReservaTests(SimpleTestCase):

    def setUp(self):
        self.orden_id = uuid4()
        self.cliente_id = uuid4()

        self.lineas = (
            LineaReserva("prod_0001", 2),
            LineaReserva("prod_0002", 5),
        )

        self.esperado = {
            "orden_id": str(self.orden_id),
            "cliente_id": str(self.cliente_id),
            "lineas": [
                {"producto_id": "prod_0001", "cantidad": 2},
                {"producto_id": "prod_0002", "cantidad": 5},
            ],
        }

    def test_orden_no_persistida(self):
        orden = OrdenReserva(
            id=self.orden_id,
            cliente_id=self.cliente_id,
            lineas=self.lineas,
        )

        self.assertEqual(
            _datos_reserva(orden),
            self.esperado,
        )

    def test_orden_persistida(self):
        orden = Mock()
        orden.id = self.orden_id
        orden.cliente_id = self.cliente_id
        orden.lineas.all.return_value = self.lineas

        self.assertEqual(
            _datos_reserva(orden),
            self.esperado,
        )

        orden.lineas.all.assert_called_once()



@override_settings(
    CATALOGO_API_URL="http://catalogo-prueba/api",
    CATALOGO_SERVICE_TOKEN="token-de-prueba",
)
class ErroresInventarioTests(SimpleTestCase):

    @patch("ordenes.catalogo_client.requests.request")
    def test_reserva_no_encontrada(self, mock_request):
        mock_request.return_value.status_code = 404

        with self.assertRaises(ReservaNoEncontradaError):
            _solicitar_inventario("GET", "inventario/prueba")

    @patch("ordenes.catalogo_client.requests.request")
    def test_conflicto_inventario(self, mock_request):
        mock_request.return_value.status_code = 409

        with self.assertRaises(CatalogoError):
            _solicitar_inventario("POST", "inventario/prueba")

    @patch("ordenes.catalogo_client.requests.request")
    def test_respuesta_inesperada(self, mock_request):
        for codigo in (301, 302, 405, 422):
            with self.subTest(codigo=codigo):
                mock_request.return_value.status_code = codigo

                with self.assertRaises(RespuestaCatalogoInvalidaError):
                    _solicitar_inventario("POST", "inventario/prueba")