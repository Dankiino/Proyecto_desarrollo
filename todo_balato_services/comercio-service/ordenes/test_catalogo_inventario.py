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
    CATALOGO_SERVICIO_TOKEN="token-de-prueba",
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
                "X-Service-Token": "token-de-prueba",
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

    @override_settings(CATALOGO_SERVICIO_TOKEN="")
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
            "items": [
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
    CATALOGO_SERVICIO_TOKEN="token-de-prueba",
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

@override_settings(
    CATALOGO_API_URL="http://catalogo-prueba/api",
    CATALOGO_SERVICIO_TOKEN="token-de-prueba",
)
class OperacionesInventarioTests(SimpleTestCase):

    def setUp(self):
        self.orden = OrdenReserva(
            id=uuid4(),
            cliente_id=uuid4(),
            lineas=(
                LineaReserva("prod_0001", 2),
                LineaReserva("prod_0002", 5),
            ),
        )

    @patch("ordenes.catalogo_client.requests.request")
    def test_reservar_stock(self, mock_request):
        from .inventario import reservar

        datos = _datos_reserva(self.orden)

        mock_request.return_value.status_code = 201
        mock_request.return_value.json.return_value = {
            **datos,
            "estado": "RESERVADA",
        }

        respuesta = reservar(self.orden)

        self.assertEqual(respuesta["estado"], "RESERVADA")
        self.assertEqual(
            mock_request.call_args.kwargs["json"], datos
        )
        self.assertEqual(
            mock_request.call_args.kwargs["url"],
            "http://catalogo-prueba/api/interno/reservas/",
        )
        self.assertEqual(
            mock_request.call_args.kwargs["method"], "POST"
        )

    @patch("ordenes.catalogo_client.requests.request")
    def test_confirmar_stock(self, mock_request):
        from .inventario import consolidar

        mock_request.return_value.status_code = 200
        mock_request.return_value.json.return_value = {
            "orden_id": str(self.orden.id),
            "estado": "CONFIRMADA",
        }

        respuesta = consolidar(self.orden)

        self.assertEqual(respuesta["estado"], "CONFIRMADA")
        self.assertEqual(
            mock_request.call_args.kwargs["url"],
            f"http://catalogo-prueba/api/interno/reservas/"
            f"{self.orden.id}/confirmar/",
        )
        self.assertEqual(
            mock_request.call_args.kwargs["method"], "POST"
        )

    @patch("ordenes.catalogo_client.requests.request")
    def test_liberar_stock(self, mock_request):
        from .inventario import liberar

        mock_request.return_value.status_code = 200
        mock_request.return_value.json.return_value = {
            "orden_id": str(self.orden.id),
            "estado": "LIBERADA",
        }

        respuesta = liberar(self.orden)

        self.assertEqual(respuesta["estado"], "LIBERADA")
        self.assertEqual(
            mock_request.call_args.kwargs["url"],
            f"http://catalogo-prueba/api/interno/reservas/"
            f"{self.orden.id}/liberar/",
        )
        self.assertEqual(
            mock_request.call_args.kwargs["method"], "POST"
        )
    @patch("ordenes.catalogo_client.requests.request")
    def test_stock_insuficiente(self, mock_request):
        from .inventario import reservar, InventarioNoDisponible
        from .catalogo_client import StockInsuficienteError

        mock_request.return_value.status_code = 409
        mock_request.return_value.json.return_value = {
            "error": {
                "codigo": "stock_insuficiente",
                "mensaje": "No hay stock suficiente.",
            }
        }

        with self.assertRaises(InventarioNoDisponible) as error:
            reservar(self.orden)

        self.assertIsInstance(
            error.exception.__cause__,
            StockInsuficienteError,
        )

    @patch("ordenes.catalogo_client.requests.request")
    def test_reserva_incompleta(self, mock_request):
        from .inventario import reservar, InventarioNoDisponible

        mock_request.return_value.status_code = 201
        mock_request.return_value.json.return_value = {
            "orden_id": str(self.orden.id),
            "estado": "RESERVADA",
            "items": [
                {"producto_id": "prod_0001", "cantidad": 2},
            ],
        }

        with self.assertRaises(InventarioNoDisponible):
            reservar(self.orden)

    @patch("ordenes.catalogo_client.requests.request")
    def test_estado_reserva_incorrecto(self, mock_request):
        from .inventario import reservar, InventarioNoDisponible

        mock_request.return_value.status_code = 200
        mock_request.return_value.json.return_value = {
            **_datos_reserva(self.orden),
            "estado": "LIBERADA",
        }

        with self.assertRaises(InventarioNoDisponible):
            reservar(self.orden)

    @patch("ordenes.catalogo_client.requests.request")
    def test_orden_incorrecta(self, mock_request):
        from .inventario import reservar, InventarioNoDisponible

        mock_request.return_value.status_code = 201
        mock_request.return_value.json.return_value = {
            **_datos_reserva(self.orden),
            "orden_id": str(uuid4()),
            "estado": "RESERVADA",
        }

        with self.assertRaises(InventarioNoDisponible):
            reservar(self.orden)

    @patch("ordenes.catalogo_client.requests.request")
    def test_consultar_productos(self, mock_request):
        from .catalogo_client import consultar_productos

        items = _datos_reserva(self.orden)["items"]

        resultados = [
            {
                "producto_id": "prod_0001",
                "nombre": "Producto de prueba",
                "precio": 15000,
                "moneda": "CLP",
                "stock_fisico": 10,
                "stock_reservado": 2,
                "stock_disponible": 8,
                "cantidad_solicitada": 2,
                "stock_suficiente": True,
            },
            {
                "producto_id": "prod_0002",
                "nombre": "Producto de prueba 2",
                "precio": 10000,
                "moneda": "CLP",
                "stock_fisico": 10,
                "stock_reservado": 1,
                "stock_disponible": 9,
                "cantidad_solicitada": 5,
                "stock_suficiente": True,
            },
        ]

        mock_request.return_value.status_code = 200
        mock_request.return_value.json.return_value = {
            "results": resultados,
        }

        respuesta = consultar_productos(items)

        self.assertEqual(respuesta, resultados)
        self.assertEqual(
            mock_request.call_args.kwargs["url"],
            "http://catalogo-prueba/api/interno/productos/consulta/",
        )
        self.assertEqual(
            mock_request.call_args.kwargs["method"], "POST"
        )
        self.assertEqual(
            mock_request.call_args.kwargs["json"],
            {"items": items},
        )

    @patch("ordenes.catalogo_client.requests.request")
    def test_consultar_reserva(self, mock_request):
        from .catalogo_client import consultar_reserva

        datos = {
            **_datos_reserva(self.orden),
            "estado": "RESERVADA",
        }

        mock_request.return_value.status_code = 200
        mock_request.return_value.json.return_value = datos

        respuesta = consultar_reserva(self.orden.id)

        self.assertEqual(respuesta, datos)
        self.assertEqual(
            mock_request.call_args.kwargs["url"],
            f"http://catalogo-prueba/api/interno/reservas/"
            f"{self.orden.id}/",
        )
        self.assertEqual(
            mock_request.call_args.kwargs["method"], "GET"
        )

    @patch("ordenes.inventario.catalogo_client.consultar_reserva")
    def test_verificar_reserva_activa(self, consultar):
        from .inventario import verificar_reserva

        consultar.return_value = {
            "orden_id": str(self.orden.id),
            "estado": "RESERVADA",
            "items": [
                {"producto_id": "prod_0001", "cantidad": 2},
                {"producto_id": "prod_0002", "cantidad": 5},
            ],
        }

        respuesta = verificar_reserva(self.orden)

        self.assertEqual(respuesta["estado"], "RESERVADA")
        consultar.assert_called_once_with(self.orden.id)

    @patch("ordenes.inventario.catalogo_client.consultar_reserva")
    def test_verificar_reserva_liberada(self, consultar):
        from .inventario import (
            verificar_reserva,
            InventarioNoDisponible,
        )

        consultar.return_value = {
            "orden_id": str(self.orden.id),
            "estado": "LIBERADA",
        }

        with self.assertRaises(InventarioNoDisponible):
            verificar_reserva(self.orden)

    @patch("ordenes.inventario.catalogo_client.consultar_reserva")
    def test_verificar_reserva_cantidad_incorrecta(self, consultar):
        from .inventario import (
            verificar_reserva,
            InventarioNoDisponible,
        )

        consultar.return_value = {
            "orden_id": str(self.orden.id),
            "estado": "RESERVADA",
            "items": [
                {"producto_id": "prod_0001", "cantidad": 1},
                {"producto_id": "prod_0002", "cantidad": 5},
            ],
        }

        with self.assertRaises(InventarioNoDisponible):
            verificar_reserva(self.orden)