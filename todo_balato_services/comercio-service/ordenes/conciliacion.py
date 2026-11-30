import logging
import re
from decimal import Decimal, InvalidOperation
from functools import partial
from django.db import transaction
from django.utils import timezone

from . import inventario, notificaciones, webpay
from .models import EjecucionConciliacion, Orden, Pago, RevisionAdministrativa

log = logging.getLogger(__name__)


def _sanear_error(exc):
    nombre_clase = type(exc).__name__ if exc else "Error"
    mensaje = str(exc) if exc else ""
    mensaje = re.sub(
        r"(?i)(token|api[_-]?key|secret|password|authorization|bearer)\s*[:=]\s*[^\s,;]+",
        r"\1=[REDACTED]",
        mensaje,
    )
    mensaje = re.sub(r"\b[0-9a-fA-F]{24,}\b", "[TOKEN_OCULTO]", mensaje)
    mensaje = mensaje.strip()
    if not mensaje:
        return nombre_clase
    return f"{nombre_clase}: {mensaje}"[:500]


def _registrar_ejecucion(
    orden, resultado, requiere_revision_manual=False, error=None, administrador_id=None,
):
    if administrador_id is not None:
        return RevisionAdministrativa.objects.create(
            orden=orden,
            administrador_id=administrador_id,
            resultado=resultado,
            requiere_revision_manual=requiere_revision_manual,
        )

    error_saneado = _sanear_error(error) if error else None
    ejecucion = EjecucionConciliacion.objects.filter(orden=orden).order_by("-ejecutado_en").first()
    if ejecucion:
        ejecucion.intentos += 1
        ejecucion.resultado = resultado
        ejecucion.requiere_revision_manual = requiere_revision_manual
        ejecucion.ultimo_error = error_saneado
        ejecucion.save()
        return ejecucion

    return EjecucionConciliacion.objects.create(
        orden=orden,
        resultado=resultado,
        requiere_revision_manual=requiere_revision_manual,
        intentos=1,
        ultimo_error=error_saneado,
    )


def _intentar_consolidar_stock(orden):
    try:
        inventario.consolidar(orden)
    except Exception as exc:
        log.warning(
            "Conciliacion: no se pudo consolidar stock orden=%s (%s)",
            orden.id,
            type(exc).__name__,
        )
        return False, exc
    return True, None


def _intentar_liberar_stock(orden):
    try:
        inventario.liberar(orden)
    except Exception as exc:
        log.warning(
            "Conciliacion: no se pudo liberar stock orden=%s (%s)",
            orden.id,
            type(exc).__name__,
        )
        return False, exc
    return True, None


def _consultar_y_evaluar_webpay(orden, pago):
    if not pago or not pago.token_ws:
        return "NO_APROBADO", None
    if pago.estado == "APROBADO":
        return "APROBADO", None
    if pago.estado == "INCONSISTENTE":
        return "INCONSISTENTE", "Monto u orden inconsistente con Webpay."
    if pago.estado in ("RECHAZADO", "CANCELADO"):
        return "NO_APROBADO", None

    try:
        r = webpay.consultar(pago.token_ws)
        if isinstance(r, dict) and r.get("status") == "INITIALIZED":
            r = webpay.confirmar(pago.token_ws)
    except Exception as exc:
        if "aborted" in str(exc).lower():
            pago.estado = "CANCELADO"
            pago.save()
            return "NO_APROBADO", None
        pago.estado = "POR_VERIFICAR"
        pago.save()
        return "SIN_RESPUESTA", exc

    if not isinstance(r, dict):
        pago.estado = "POR_VERIFICAR"
        pago.save()
        return "SIN_RESPUESTA", RuntimeError("Respuesta inválida de Webpay.")

    status = r.get("status")
    response_code = r.get("response_code")

    if status != "AUTHORIZED" or response_code != 0:
        pago.estado = "RECHAZADO"
        pago.save()
        return "NO_APROBADO", None

    try:
        monto_coincide = Decimal(str(r.get("amount"))) == orden.total
    except InvalidOperation:
        monto_coincide = False
    if r.get("buy_order") != pago.buy_order or not monto_coincide:
        pago.estado = "INCONSISTENTE"
        pago.save()
        return "INCONSISTENTE", "Webpay autorizó pero buy_order o monto no coinciden."

    pago.estado = "APROBADO"
    pago.monto_verificado = orden.total
    pago.moneda_verificada = orden.moneda
    pago.save()
    return "APROBADO", None


def conciliar_orden(orden_id, ahora=None, *, administrador_id=None):
    ejecucion = _conciliar_orden_tx(orden_id, ahora=ahora, administrador_id=administrador_id)
    if ejecucion and ejecucion.resultado == "CONFIRMADA_TARDIA":
        notificaciones.enviar_confirmacion_compra(orden_id)
    return ejecucion


def _conciliar_orden_tx(orden_id, ahora=None, *, administrador_id=None):
    registrar = partial(_registrar_ejecucion, administrador_id=administrador_id)
    referencia_tiempo = ahora or timezone.now()

    with transaction.atomic():
        orden = Orden.objects.select_for_update().filter(id=orden_id).first()
        if not orden:
            return None

        pago = Pago.objects.select_for_update().filter(orden=orden).first()

        if orden.estado == "CONFIRMADA":
            return registrar(orden, "SIN_CAMBIOS", requiere_revision_manual=False)

        if orden.estado == "VENCIDA":
            if pago and pago.token_ws and pago.estado not in ("RECHAZADO", "CANCELADO"):
                decision, err = _consultar_y_evaluar_webpay(orden, pago)
                if decision == "APROBADO":
                    orden.estado = "REVISION_REQUERIDA"
                    orden.save()
                    return registrar(
                        orden,
                        "REVISION_MANUAL",
                        requiere_revision_manual=True,
                        error=err or RuntimeError("Pago aprobado en orden previamente marcada como VENCIDA."),
                    )
            return registrar(orden, "SIN_CAMBIOS", requiere_revision_manual=False)

        if orden.estado in ("RECHAZADA", "CANCELADA"):
            return registrar(orden, "SIN_CAMBIOS", requiere_revision_manual=False)

        if orden.estado == "REVISION_REQUERIDA":
            if pago and pago.estado == "INCONSISTENTE":
                return registrar(
                    orden,
                    "REVISION_MANUAL",
                    requiere_revision_manual=True,
                    error=RuntimeError("Pago INCONSISTENTE requiere revisión manual."),
                )
            if pago and pago.estado == "APROBADO":
                ok_consolidar, err_consolidar = _intentar_consolidar_stock(orden)
                if ok_consolidar:
                    orden.estado = "CONFIRMADA"
                    if not orden.confirmada_en:
                        orden.confirmada_en = referencia_tiempo
                    orden.save()
                    return registrar(orden, "CONFIRMADA_TARDIA", requiere_revision_manual=False)
                return registrar(
                    orden,
                    "REVISION_MANUAL",
                    requiere_revision_manual=True,
                    error=err_consolidar,
                )
            return registrar(
                orden,
                "REVISION_MANUAL",
                requiere_revision_manual=True,
                error=RuntimeError("Orden en REVISION_REQUERIDA pendiente de intervención manual."),
            )

        expirada = bool(orden.reserva_expira_en and orden.reserva_expira_en <= referencia_tiempo)
        confirmacion_pendiente = orden.estado == "CONFIRMACION_PENDIENTE" or (
            administrador_id is not None and pago is not None
            and pago.estado in ("POR_VERIFICAR", "INCONSISTENTE")
        )
        if not expirada and not confirmacion_pendiente:
            return registrar(orden, "SIN_CAMBIOS", requiere_revision_manual=False)

        if confirmacion_pendiente:
            decision, err = _consultar_y_evaluar_webpay(orden, pago)
            if decision == "APROBADO":
                ok_consolidar, err_consolidar = _intentar_consolidar_stock(orden)
                if ok_consolidar:
                    orden.estado = "CONFIRMADA"
                    if not orden.confirmada_en:
                        orden.confirmada_en = referencia_tiempo
                    orden.save()
                    return registrar(orden, "CONFIRMADA_TARDIA", requiere_revision_manual=False)
                orden.estado = "REVISION_REQUERIDA"
                orden.save()
                return registrar(
                    orden,
                    "REVISION_MANUAL",
                    requiere_revision_manual=True,
                    error=err_consolidar,
                )
            if decision == "INCONSISTENTE":
                orden.estado = "REVISION_REQUERIDA"
                orden.save()
                return registrar(
                    orden,
                    "REVISION_MANUAL",
                    requiere_revision_manual=True,
                    error=err,
                )
            if decision == "SIN_RESPUESTA":
                return registrar(
                    orden,
                    "ERROR",
                    requiere_revision_manual=True,
                    error=err,
                )
            orden.estado = "VENCIDA"
            orden.save()
            ok_liberar, err_liberar = _intentar_liberar_stock(orden)
            if not ok_liberar:
                return registrar(
                    orden,
                    "VENCIDA_LIBERADA",
                    requiere_revision_manual=True,
                    error=err_liberar,
                )
            return registrar(orden, "VENCIDA_LIBERADA", requiere_revision_manual=False)

        decision, err = _consultar_y_evaluar_webpay(orden, pago)

        if decision == "APROBADO":
            ok_consolidar, err_consolidar = _intentar_consolidar_stock(orden)
            if ok_consolidar:
                orden.estado = "CONFIRMADA"
                if not orden.confirmada_en:
                    orden.confirmada_en = referencia_tiempo
                orden.save()
                return registrar(orden, "CONFIRMADA_TARDIA", requiere_revision_manual=False)
            orden.estado = "REVISION_REQUERIDA"
            orden.save()
            return registrar(
                orden,
                "REVISION_MANUAL",
                requiere_revision_manual=True,
                error=err_consolidar,
            )

        if decision == "INCONSISTENTE":
            orden.estado = "REVISION_REQUERIDA"
            orden.save()
            return registrar(
                orden,
                "REVISION_MANUAL",
                requiere_revision_manual=True,
                error=err,
            )

        if decision == "SIN_RESPUESTA":
            return registrar(
                orden,
                "ERROR",
                requiere_revision_manual=True,
                error=err,
            )

        orden.estado = "VENCIDA"
        orden.save()
        ok_liberar, err_liberar = _intentar_liberar_stock(orden)
        if not ok_liberar:
            return registrar(
                orden,
                "VENCIDA_LIBERADA",
                requiere_revision_manual=True,
                error=err_liberar,
            )
        return registrar(orden, "VENCIDA_LIBERADA", requiere_revision_manual=False)


def conciliar_ordenes_vencidas(ahora=None, limite=None):
    referencia_tiempo = ahora or timezone.now()

    qs = (
        Orden.objects.filter(
            estado__in=["PENDIENTE_PAGO", "CONFIRMACION_PENDIENTE", "REVISION_REQUERIDA"]
        )
        .filter(reserva_expira_en__lte=referencia_tiempo)
        .order_by("reserva_expira_en", "creado_en")
    )

    if limite is not None and limite > 0:
        qs = qs[:limite]

    resultados = []
    for orden_id in qs.values_list("id", flat=True):
        ejecucion = conciliar_orden(orden_id, ahora=referencia_tiempo)
        if ejecucion:
            resultados.append(ejecucion)
    return resultados
