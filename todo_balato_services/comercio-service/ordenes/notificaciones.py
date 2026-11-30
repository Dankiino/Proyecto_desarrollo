"""Envío, registro y reintento de correos de confirmación de compra."""

import logging
import os

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import Notificacion, Orden, Pago

log = logging.getLogger(__name__)

MAX_ERROR = 400


def _formatear_clp(monto):
    return f"${int(monto):,}".replace(",", ".")


def _resumen_lineas(orden):
    lineas = list(orden.lineas.all())
    if not lineas:
        return "  (Sin detalle de productos)"
    return "\n".join(
        f"  - {l.nombre_producto} x{l.cantidad}: {_formatear_clp(l.subtotal)} ({_formatear_clp(l.precio_unitario)} c/u)"
        for l in lineas
    )


def _asunto_y_cuerpo(orden, tipo):
    fecha = (orden.confirmada_en or timezone.now()).strftime("%d/%m/%Y %H:%M UTC")
    total = f"{_formatear_clp(orden.total)} {orden.moneda}"
    detalle = _resumen_lineas(orden)

    if tipo == "CONFIRMACION_CLIENTE":
        asunto = f"Todo Balato — Compra confirmada ({orden.id})"
        cuerpo = (
            "¡Gracias por tu compra en Todo Balato!\n\n"
            f"Orden: {orden.id}\n"
            f"Fecha de confirmación: {fecha}\n"
            f"Total pagado: {total}\n\n"
            f"Detalle de productos:\n{detalle}\n\n"
            "Tu pedido fue verificado y confirmado correctamente."
        )
    else:
        asunto = f"[Admin] Nueva compra confirmada ({orden.id})"
        cuerpo = (
            "Se confirmó una nueva compra en Todo Balato.\n\n"
            f"Orden: {orden.id}\n"
            f"Cliente: {orden.cliente_correo or orden.cliente_id}\n"
            f"Fecha de confirmación: {fecha}\n"
            f"Total verificado: {total}\n\n"
            f"Detalle de productos:\n{detalle}\n"
        )
    return asunto, cuerpo


def _sanitizar_error(exc, orden):
    texto = f"{type(exc).__name__}: {exc}".strip()
    secretos = [
        os.getenv("EMAIL_HOST_PASSWORD", ""),
        os.getenv("WEBPAY_API_KEY", ""),
        os.getenv("JWT_SIGNING_KEY", ""),
        os.getenv("CATALOGO_SERVICIO_TOKEN", ""),
    ]
    pago = Pago.objects.filter(orden=orden).only("token_ws").first()
    if pago and pago.token_ws:
        secretos.append(pago.token_ws)
    for secreto in secretos:
        if secreto:
            texto = texto.replace(secreto, "[REDACTADO]")
    return texto[:MAX_ERROR]


def _orden_verificada(orden):
    if orden is None or orden.estado != "CONFIRMADA":
        return False
    return Pago.objects.filter(orden=orden, estado="APROBADO").exists()


def _entregar(notificacion_id, permitir_fallida=False):
    with transaction.atomic():
        notif = (
            Notificacion.objects.select_for_update()
            .select_related("orden")
            .filter(id=notificacion_id)
            .first()
        )
        if not notif or notif.estado == "ENVIADO":
            return notif
        if notif.estado == "FALLIDO" and not permitir_fallida:
            return notif
        if not _orden_verificada(notif.orden):
            return notif

        asunto, cuerpo = _asunto_y_cuerpo(notif.orden, notif.tipo)
        notif.intentos += 1
        try:
            send_mail(
                subject=asunto,
                message=cuerpo,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[notif.destinatario],
                fail_silently=False,
            )
        except Exception as exc:
            max_intentos = getattr(settings, "NOTIFICACION_MAX_INTENTOS", 3)
            notif.ultimo_error = _sanitizar_error(exc, notif.orden)
            notif.estado = "FALLIDO" if notif.intentos >= max_intentos else "PENDIENTE"
            notif.save(update_fields=["intentos", "ultimo_error", "estado", "actualizado_en"])
            log.warning(
                "Envío de correo falló orden=%s tipo=%s intento=%s estado=%s",
                notif.orden_id,
                notif.tipo,
                notif.intentos,
                notif.estado,
            )
            return notif

        notif.estado = "ENVIADO"
        notif.enviado_en = timezone.now()
        notif.ultimo_error = ""
        notif.save(update_fields=["intentos", "estado", "enviado_en", "ultimo_error", "actualizado_en"])
        log.info("Correo enviado orden=%s tipo=%s", notif.orden_id, notif.tipo)
        return notif


def enviar_confirmacion_compra(orden_id):
    """Registra y envía los avisos al cliente y administración si la compra está verificada."""
    orden = Orden.objects.prefetch_related("lineas").filter(id=orden_id).first()
    if not _orden_verificada(orden):
        return []

    destinos = []
    if orden.cliente_correo:
        destinos.append(("CONFIRMACION_CLIENTE", orden.cliente_correo))
    admin_correo = (getattr(settings, "ADMIN_NOTIFICATION_EMAIL", "") or "").strip()
    if admin_correo:
        destinos.append(("CONFIRMACION_ADMIN", admin_correo))

    resultados = []
    for tipo, destinatario in destinos:
        notif, _ = Notificacion.objects.get_or_create(
            orden=orden,
            tipo=tipo,
            defaults={"destinatario": destinatario},
        )
        if notif.estado == "PENDIENTE":
            notif = _entregar(notif.id)
        resultados.append(notif)
    return resultados


def reintentar_notificaciones(incluir_fallidas=False):
    """Reintenta avisos pendientes (o fallidos si se solicita) de compras confirmadas."""
    estados = ["PENDIENTE", "FALLIDO"] if incluir_fallidas else ["PENDIENTE"]
    ids = list(
        Notificacion.objects.filter(
            estado__in=estados,
            orden__estado="CONFIRMADA",
            orden__pago__estado="APROBADO",
        )
        .order_by("creado_en")
        .values_list("id", flat=True)
    )
    resumen = {"procesadas": 0, "enviadas": 0, "pendientes": 0, "fallidas": 0}
    for notif_id in ids:
        notif = _entregar(notif_id, permitir_fallida=incluir_fallidas)
        if not notif:
            continue
        resumen["procesadas"] += 1
        if notif.estado == "ENVIADO":
            resumen["enviadas"] += 1
        elif notif.estado == "FALLIDO":
            resumen["fallidas"] += 1
        else:
            resumen["pendientes"] += 1
    return resumen
