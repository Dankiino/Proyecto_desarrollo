"""Pruebas de envío, idempotencia, reintentos y privacidad de correos de compra."""

from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from .conciliacion import conciliar_orden
from .models import DetalleOrden, Notificacion, Orden, Pago
from .notificaciones import enviar_confirmacion_compra, reintentar_notificaciones

CLIENTE_ID = "11111111-1111-4111-8111-111111111111"
CLIENTE_CORREO = "cliente@example.com"
ADMIN_CORREO = "admin@todobalato.example"
OK = {"status": "AUTHORIZED", "response_code": 0, "amount": 11980}


def crear_compra(estado_orden="PENDIENTE_PAGO", estado_pago="PENDIENTE", token_ws="tok_secreto_123"):
    orden = Orden.objects.create(
        cliente_id=CLIENTE_ID,
        cliente_correo=CLIENTE_CORREO,
        estado=estado_orden,
        total=11980,
        idempotency_key=f"k-{Orden.objects.count()}",
        reserva_expira_en=timezone.now() - timedelta(minutes=1),
    )
    DetalleOrden.objects.create(
        orden=orden,
        producto_id="prod_0001",
        nombre_producto="Set de 6 vasos",
        precio_unitario=5990,
        cantidad=2,
        subtotal=11980,
    )
    pago = Pago.objects.create(
        orden=orden,
        token_ws=token_ws,
        buy_order="O" + orden.id.hex[:25],
        estado=estado_pago,
    )
    return orden, pago


@override_settings(
    ADMIN_NOTIFICATION_EMAIL=ADMIN_CORREO,
    DEFAULT_FROM_EMAIL="Todo Balato <no-reply@todobalato.example>",
    NOTIFICACION_MAX_INTENTOS=3,
)
class NotificacionesCompraTests(TestCase):
    def setUp(self):
        for nombre in ("webpay", "inventario"):
            p = patch(f"ordenes.pagos.{nombre}")
            setattr(self, nombre, p.start())
            self.addCleanup(p.stop)
        self.orden, self.pago = crear_compra()
        self.webpay.confirmar.return_value = {**OK, "buy_order": self.pago.buy_order}

    def retorno(self, **params):
        return self.client.get("/api/pagos/webpay/retorno", params)

    def test_envia_correo_a_cliente_y_admin_al_confirmar_pago(self):
        self.retorno(token_ws=self.pago.token_ws)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual({m.to[0] for m in mail.outbox}, {CLIENTE_CORREO, ADMIN_CORREO})
        for correo in mail.outbox:
            self.assertIn(str(self.orden.id), correo.body)
            self.assertIn("Set de 6 vasos", correo.body)
            self.assertNotIn(self.pago.token_ws, correo.body)
            self.assertNotIn(self.pago.token_ws, correo.subject)

        notifs = {n.tipo: n for n in Notificacion.objects.filter(orden=self.orden)}
        self.assertEqual(set(notifs), {"CONFIRMACION_CLIENTE", "CONFIRMACION_ADMIN"})
        for n in notifs.values():
            self.assertEqual((n.estado, n.intentos), ("ENVIADO", 1))
            self.assertIsNotNone(n.enviado_en)
            self.assertEqual(n.ultimo_error, "")

    def test_confirmacion_tardia_en_conciliacion_envia_correos_una_vez(self):
        with patch("ordenes.conciliacion.webpay") as wp, patch("ordenes.conciliacion.inventario"):
            wp.consultar.return_value = {**OK, "buy_order": self.pago.buy_order}
            ejecucion = conciliar_orden(self.orden.id)
            self.assertEqual(ejecucion.resultado, "CONFIRMADA_TARDIA")
            self.assertEqual(len(mail.outbox), 2)
            conciliar_orden(self.orden.id)
            self.assertEqual(len(mail.outbox), 2)

    def test_no_envia_correos_sin_pago_verificado(self):
        self.webpay.confirmar.side_effect = Exception("timeout")
        self.retorno(token_ws=self.pago.token_ws)
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(Notificacion.objects.count(), 0)
        self.assertEqual(enviar_confirmacion_compra(self.orden.id), [])

    def test_no_envia_correos_en_rechazo_cancelacion_o_inconsistencia(self):
        self.webpay.confirmar.return_value = {"status": "FAILED", "response_code": -1}
        self.retorno(token_ws=self.pago.token_ws)
        self.assertEqual(len(mail.outbox), 0)

        _, pago2 = crear_compra(token_ws="tok_cancel")
        self.retorno(TBK_TOKEN="tok_cancel")
        self.assertEqual(len(mail.outbox), 0)

        _, pago3 = crear_compra(token_ws="tok_inc")
        self.webpay.confirmar.return_value = {**OK, "buy_order": pago3.buy_order, "amount": 1}
        self.retorno(token_ws="tok_inc")
        self.assertEqual(len(mail.outbox), 0)

        _, pago4 = crear_compra(token_ws="tok_cons")
        self.webpay.confirmar.return_value = {**OK, "buy_order": pago4.buy_order}
        self.inventario.consolidar.side_effect = Exception("catalogo caido")
        self.retorno(token_ws="tok_cons")
        self.assertEqual(len(mail.outbox), 0)

    def test_evento_repetido_no_duplica_correos(self):
        self.retorno(token_ws=self.pago.token_ws)
        self.retorno(token_ws=self.pago.token_ws)
        enviar_confirmacion_compra(self.orden.id)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(Notificacion.objects.filter(orden=self.orden).count(), 2)
        for n in Notificacion.objects.filter(orden=self.orden):
            self.assertEqual(n.intentos, 1)

    def test_proveedor_fuera_de_linea_registra_error_y_reintenta_sin_duplicar(self):
        with patch(
            "ordenes.notificaciones.send_mail",
            side_effect=ConnectionRefusedError(f"SMTP caido {self.pago.token_ws}"),
        ):
            self.retorno(token_ws=self.pago.token_ws)

        self.orden.refresh_from_db()
        self.assertEqual(self.orden.estado, "CONFIRMADA")
        self.assertEqual(len(mail.outbox), 0)

        for n in Notificacion.objects.filter(orden=self.orden):
            self.assertEqual((n.estado, n.intentos), ("PENDIENTE", 1))
            self.assertIn("ConnectionRefusedError", n.ultimo_error)
            self.assertNotIn(self.pago.token_ws, n.ultimo_error)
            self.assertIn("[REDACTADO]", n.ultimo_error)

        call_command("reintentar_notificaciones")
        self.assertEqual(len(mail.outbox), 2)
        for n in Notificacion.objects.filter(orden=self.orden):
            self.assertEqual((n.estado, n.intentos), ("ENVIADO", 2))
            self.assertEqual(n.ultimo_error, "")

        self.assertEqual(reintentar_notificaciones()["procesadas"], 0)
        self.assertEqual(len(mail.outbox), 2)

    def test_marca_como_fallido_tras_agotar_intentos(self):
        with patch("ordenes.notificaciones.send_mail", side_effect=OSError("timeout")):
            self.retorno(token_ws=self.pago.token_ws)
            reintentar_notificaciones()
            reintentar_notificaciones()

        for n in Notificacion.objects.filter(orden=self.orden):
            self.assertEqual((n.estado, n.intentos), ("FALLIDO", 3))
            self.assertIn("OSError", n.ultimo_error)

        self.assertEqual(reintentar_notificaciones()["procesadas"], 0)
        self.assertEqual(reintentar_notificaciones(incluir_fallidas=True)["enviadas"], 2)
        self.assertEqual(len(mail.outbox), 2)
