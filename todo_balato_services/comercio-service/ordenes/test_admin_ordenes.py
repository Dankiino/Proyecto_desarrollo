from datetime import datetime, timezone
from unittest.mock import patch
from uuid import uuid4

from django.test import TestCase
from rest_framework.test import APIClient

from .authentication import UsuarioRemoto
from .models import DetalleOrden, Orden, Pago, RevisionAdministrativa


BASE = "/api/admin/ordenes"


class AdminOrdenesTests(TestCase):
    def setUp(self):
        notificar = patch("ordenes.conciliacion.notificaciones.enviar_confirmacion_compra")
        self.notificar = notificar.start()
        self.addCleanup(notificar.stop)
        self.api = APIClient()
        self.admin_id = str(uuid4())
        self.autenticar("ADMIN", "ACTIVO")
        self.orden = self.crear("CONFIRMACION_PENDIENTE", 20)

    def autenticar(self, rol, estado):
        self.api.force_authenticate(UsuarioRemoto({
            "id": self.admin_id, "rol": rol, "estado": estado,
        }))

    def crear(self, estado, dia):
        orden = Orden.objects.create(
            cliente_id=uuid4(), estado=estado, total=1000, idempotency_key=str(uuid4()),
        )
        Orden.objects.filter(pk=orden.pk).update(
            creado_en=datetime(2026, 11, dia, 23, 59, tzinfo=timezone.utc),
        )
        return orden

    def test_filtros_paginacion_y_atencion(self):
        self.crear("CONFIRMADA", 20)
        self.crear("CONFIRMACION_PENDIENTE", 21)
        for _ in range(20):
            self.crear("PENDIENTE_PAGO", 19)

        respuesta = self.api.get(BASE, {
            "desde": "2026-11-20", "hasta": "2026-11-20", "solo_atencion": "true",
            "estado": "CONFIRMACION_PENDIENTE",
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data["count"], 1)
        self.assertEqual(respuesta.data["results"][0]["id"], str(self.orden.id))
        self.assertTrue(respuesta.data["results"][0]["requiere_atencion"])
        pagina = self.api.get(BASE, {"page": 2})
        self.assertEqual(len(pagina.data["results"]), 3)
        self.assertIsNotNone(pagina.data["previous"])
        self.assertEqual(self.api.get(BASE, {"estado": "otro"}).status_code, 400)
        self.assertEqual(self.api.get(BASE, {"desde": "2026-11-21", "hasta": "2026-11-20"}).status_code, 400)

    def test_pago_por_verificar_tambien_se_destaca(self):
        orden = self.crear("PENDIENTE_PAGO", 21)
        Pago.objects.create(orden=orden, estado="POR_VERIFICAR")
        respuesta = self.api.get(BASE, {"solo_atencion": "true"})
        self.assertEqual(respuesta.data["count"], 2)

    def test_acceso_en_todas_las_rutas(self):
        rutas = (
            (self.api.get, BASE),
            (self.api.get, f"{BASE}/{self.orden.id}"),
            (self.api.post, f"{BASE}/{self.orden.id}/revision"),
        )
        self.api.force_authenticate(user=None)
        for solicitar, ruta in rutas:
            self.assertEqual(solicitar(ruta).status_code, 401)
        for rol, estado in (("CLIENTE", "ACTIVO"), ("ADMIN", "BLOQUEADO")):
            self.autenticar(rol, estado)
            for solicitar, ruta in rutas:
                self.assertEqual(solicitar(ruta).status_code, 403)

    def test_pedido_inexistente(self):
        ruta = f"{BASE}/{uuid4()}"
        self.assertEqual(self.api.get(ruta).status_code, 404)
        self.assertEqual(self.api.post(ruta + "/revision").status_code, 404)

    @patch("ordenes.conciliacion.inventario.consolidar")
    @patch("ordenes.conciliacion.webpay.consultar")
    def test_detalle_y_revision_repetida(self, consultar, consolidar):
        Pago.objects.create(
            orden=self.orden, token_ws="token-privado", id_externo="id-privado",
            estado="POR_VERIFICAR", buy_order="ORDEN1",
        )
        DetalleOrden.objects.create(
            orden=self.orden, producto_id="producto", nombre_producto="Producto guardado",
            precio_unitario=1000, cantidad=1, subtotal=1000,
        )
        consultar.return_value = {
            "status": "AUTHORIZED", "response_code": 0, "amount": 1000, "buy_order": "ORDEN1",
        }
        self.orden.cliente_correo = "cliente@example.test"
        self.orden.save(update_fields=["cliente_correo"])
        ruta = f"{BASE}/{self.orden.id}"
        detalle = self.api.get(ruta)
        self.assertEqual(detalle.data["lineas"][0]["nombre_producto"], "Producto guardado")
        self.assertEqual(detalle.data["cliente_id"], str(self.orden.cliente_id))
        self.assertEqual(detalle.data["cliente_correo"], "cliente@example.test")
        for resultado in ("CONFIRMADA_TARDIA", "SIN_CAMBIOS"):
            respuesta = self.api.post(ruta + "/revision")
            self.assertEqual(respuesta.status_code, 200)
            self.assertEqual(respuesta.data["revision"]["resultado"], resultado)
            self.assertEqual(respuesta.data["orden"]["pago"]["estado"], "APROBADO")
            self.assertNotContains(respuesta, "token-privado")
            self.assertNotContains(respuesta, "id-privado")
        self.assertNotContains(detalle, "token-privado")
        self.assertNotContains(detalle, "id-privado")
        self.assertEqual(RevisionAdministrativa.objects.filter(administrador_id=self.admin_id).count(), 2)
        self.assertEqual(self.api.get(ruta).data["ultima_revision"]["resultado"], "SIN_CAMBIOS")
        self.notificar.assert_called_once_with(self.orden.id)
        consultar.assert_called_once_with("token-privado")
        consolidar.assert_called_once()

    @patch("ordenes.conciliacion.inventario.consolidar")
    @patch("ordenes.conciliacion.webpay.consultar")
    def test_monto_invalido_no_aprueba(self, consultar, consolidar):
        Pago.objects.create(orden=self.orden, token_ws="privado", buy_order="ORDEN1")
        consultar.return_value = {
            "status": "AUTHORIZED", "response_code": 0, "amount": "sin monto", "buy_order": "ORDEN1",
        }
        respuesta = self.api.post(f"{BASE}/{self.orden.id}/revision")
        self.assertEqual(respuesta.data["revision"]["resultado"], "REVISION_MANUAL")
        self.assertEqual(respuesta.data["orden"]["pago"]["estado"], "INCONSISTENTE")
        consolidar.assert_not_called()


    @patch("ordenes.conciliacion.inventario.consolidar")
    @patch("ordenes.conciliacion.webpay.consultar")
    def test_revision_de_pago_por_verificar_sin_vencimiento(self, consultar, consolidar):
        orden = self.crear("PENDIENTE_PAGO", 21)
        Pago.objects.create(orden=orden, token_ws="privado", buy_order="ORDEN2", estado="POR_VERIFICAR")
        consultar.return_value = {
            "status": "AUTHORIZED", "response_code": 0, "amount": 1000, "buy_order": "ORDEN2",
        }
        respuesta = self.api.post(f"{BASE}/{orden.id}/revision")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data["orden"]["estado"], "CONFIRMADA")
        consultar.assert_called_once_with("privado")
        consolidar.assert_called_once()
