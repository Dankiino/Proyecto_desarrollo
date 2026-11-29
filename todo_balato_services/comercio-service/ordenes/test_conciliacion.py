import uuid
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from ordenes.conciliacion import conciliar_orden, conciliar_ordenes_vencidas
from ordenes.models import DetalleOrden, EjecucionConciliacion, Orden, Pago


class ConciliacionOrdenesTests(TestCase):
    def setUp(self):
        self.ahora = timezone.now()
        self.cliente_id = uuid.uuid4()

    def _crear_orden(self, estado="PENDIENTE_PAGO", expirada=True, total=15000):
        expira_en = (
            self.ahora - timedelta(minutes=15)
            if expirada
            else self.ahora + timedelta(minutes=15)
        )
        orden = Orden.objects.create(
            cliente_id=self.cliente_id,
            estado=estado,
            moneda="CLP",
            total=total,
            idempotency_key=f"idem-{uuid.uuid4().hex[:12]}",
            reserva_expira_en=expira_en,
        )
        DetalleOrden.objects.create(
            orden=orden,
            producto_id="prod-1",
            nombre_producto="Producto de Prueba",
            precio_unitario=total,
            cantidad=1,
            subtotal=total,
        )
        return orden

    @patch("ordenes.conciliacion.inventario.liberar")
    def test_compra_abandonada_sin_pago_vence_y_libera_stock(self, mock_liberar):
        orden = self._crear_orden(estado="PENDIENTE_PAGO", expirada=True)

        ejecuciones = conciliar_ordenes_vencidas(ahora=self.ahora)

        orden.refresh_from_db()
        self.assertEqual(len(ejecuciones), 1)
        self.assertEqual(orden.estado, "VENCIDA")
        mock_liberar.assert_called_once_with(orden)
        self.assertEqual(ejecuciones[0].resultado, "VENCIDA_LIBERADA")
        self.assertFalse(ejecuciones[0].requiere_revision_manual)
        self.assertEqual(ejecuciones[0].intentos, 1)

    @patch("ordenes.conciliacion.inventario.consolidar")
    @patch("ordenes.conciliacion.webpay.consultar")
    def test_pago_aprobado_tarde_confirma_orden_y_consolida_stock(self, mock_consultar, mock_consolidar):
        orden = self._crear_orden(estado="PENDIENTE_PAGO", expirada=True, total=20000)
        buy_order = "O" + orden.id.hex[:25]
        Pago.objects.create(
            orden=orden,
            token_ws="tok_aprobado_999999999999999999999999",
            buy_order=buy_order,
            estado="PENDIENTE",
        )
        mock_consultar.return_value = {
            "status": "AUTHORIZED",
            "response_code": 0,
            "buy_order": buy_order,
            "amount": 20000,
        }

        ejec = conciliar_orden(orden.id, ahora=self.ahora)

        orden.refresh_from_db()
        self.assertEqual(orden.estado, "CONFIRMADA")
        self.assertIsNotNone(orden.confirmada_en)
        self.assertEqual(orden.pago.estado, "APROBADO")
        mock_consolidar.assert_called_once_with(orden)
        self.assertEqual(ejec.resultado, "CONFIRMADA_TARDIA")
        self.assertFalse(ejec.requiere_revision_manual)

    @patch("ordenes.conciliacion.inventario.consolidar", side_effect=RuntimeError("Catalogo fuera de linea"))
    @patch("ordenes.conciliacion.webpay.consultar")
    def test_pago_aprobado_sin_poder_descontar_stock_queda_en_revision_requerida(
        self, mock_consultar, mock_consolidar
    ):
        orden = self._crear_orden(estado="PENDIENTE_PAGO", expirada=True, total=25000)
        buy_order = "O" + orden.id.hex[:25]
        Pago.objects.create(
            orden=orden,
            token_ws="tok_catalogo_down_11112222333344445555",
            buy_order=buy_order,
            estado="PENDIENTE",
        )
        mock_consultar.return_value = {
            "status": "AUTHORIZED",
            "response_code": 0,
            "buy_order": buy_order,
            "amount": 25000,
        }

        ejec = conciliar_orden(orden.id, ahora=self.ahora)

        orden.refresh_from_db()
        self.assertEqual(orden.estado, "REVISION_REQUERIDA")
        self.assertNotEqual(orden.estado, "CONFIRMADA")
        self.assertIsNone(orden.confirmada_en)
        mock_consolidar.assert_called_once_with(orden)
        self.assertEqual(ejec.resultado, "REVISION_MANUAL")
        self.assertTrue(ejec.requiere_revision_manual)
        self.assertIn("Catalogo fuera de linea", ejec.ultimo_error or "")

    @patch("ordenes.conciliacion.inventario.liberar")
    @patch("ordenes.conciliacion.webpay.consultar", side_effect=TimeoutError("Timeout Webpay"))
    def test_webpay_sin_respuesta_no_libera_stock_y_marca_revision_manual(
        self, mock_consultar, mock_liberar
    ):
        orden = self._crear_orden(estado="PENDIENTE_PAGO", expirada=True)
        Pago.objects.create(
            orden=orden,
            token_ws="tok_timeout_abcdef1234567890abcdef1234",
            buy_order="O" + orden.id.hex[:25],
            estado="PENDIENTE",
        )

        ejec = conciliar_orden(orden.id, ahora=self.ahora)

        orden.refresh_from_db()
        self.assertEqual(orden.estado, "PENDIENTE_PAGO")
        self.assertEqual(orden.pago.estado, "POR_VERIFICAR")
        mock_liberar.assert_not_called()
        self.assertEqual(ejec.resultado, "ERROR")
        self.assertTrue(ejec.requiere_revision_manual)

    @patch("ordenes.conciliacion.inventario.liberar")
    def test_ejecucion_repetida_es_idempotente_e_incrementa_intentos(self, mock_liberar):
        orden = self._crear_orden(estado="PENDIENTE_PAGO", expirada=True)

        out1 = StringIO()
        out2 = StringIO()
        with patch("ordenes.conciliacion.timezone.now", return_value=self.ahora):
            call_command("conciliar_ordenes", stdout=out1)
            conciliar_orden(orden.id, ahora=self.ahora)
            call_command("conciliar_ordenes", stdout=out2)

        orden.refresh_from_db()
        ejecucion = EjecucionConciliacion.objects.get(orden=orden)
        self.assertEqual(orden.estado, "VENCIDA")
        mock_liberar.assert_called_once_with(orden)
        self.assertGreaterEqual(ejecucion.intentos, 2)
        self.assertEqual(ejecucion.resultado, "SIN_CAMBIOS")