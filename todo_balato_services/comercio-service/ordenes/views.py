import logging
import uuid
from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.db import DatabaseError, IntegrityError, transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from . import inventario
from .catalogo_client import (
    CatalogoNoDisponibleError,
    ProductoNoEncontradoError,
    RespuestaCatalogoInvalidaError,
    StockInsuficienteError,
    SolicitudInventarioInvalidaError,
    PermisoInventarioDenegadoError,
    obtener_producto,
)
from .models import DetalleOrden, Orden
from .permissions import EsClienteActivo

log = logging.getLogger(__name__)


def _error_validacion(campo, mensaje):
    return Response(
        {
            "error": {
                "codigo": "validacion",
                "mensaje": "Los datos enviados no son válidos.",
                "campos": {campo: [mensaje]},
            }
        },
        status=status.HTTP_400_BAD_REQUEST,
    )


def _validar_items(items):
    if not isinstance(items, list) or not items:
        return _error_validacion("items", "El carrito debe contener al menos un producto.")

    productos_vistos = set()
    for indice, item in enumerate(items):
        campo = f"items[{indice}]"
        if not isinstance(item, dict):
            return _error_validacion(campo, "Cada producto debe ser un objeto.")

        producto_id = item.get("producto_id")
        if not isinstance(producto_id, str) or not producto_id.strip():
            return _error_validacion(f"{campo}.producto_id", "Debe indicar un producto válido.")
        if producto_id in productos_vistos:
            return _error_validacion(
                f"{campo}.producto_id",
                "El producto está repetido; envíe una sola línea por producto.",
            )
        productos_vistos.add(producto_id)

        cantidad = item.get("cantidad")
        if type(cantidad) is not int or cantidad <= 0:
            return _error_validacion(
                f"{campo}.cantidad",
                "La cantidad debe ser un número entero mayor que cero.",
            )

    return None


def _coincide_con_orden(orden, cliente_id, items):
    if str(orden.cliente_id) != str(cliente_id):
        return False

    cantidades_pedidas = {
        item["producto_id"]: item["cantidad"]
        for item in items
    }
    cantidades_guardadas = {
        linea.producto_id: linea.cantidad
        for linea in orden.lineas.all()
    }
    return cantidades_pedidas == cantidades_guardadas


def _conflicto_idempotencia():
    return Response(
        {
            "error": {
                "codigo": "conflicto",
                "mensaje": "La clave Idempotency-Key ya se usó para otro pedido.",
            }
        },
        status=status.HTTP_409_CONFLICT,
    )


def _serializar_orden(orden):
    pago = getattr(orden, "pago", None)
    return {
        "orden": {
            "id": str(orden.id),
            "estado": orden.estado,
            "estado_pago": pago.estado if pago else None,
            "moneda": orden.moneda,
            "lineas": [
                {
                    "producto_id": linea.producto_id,
                    "nombre": linea.nombre_producto,
                    "precio_unitario": int(linea.precio_unitario),
                    "cantidad": linea.cantidad,
                    "subtotal": int(linea.subtotal),
                }
                for linea in orden.lineas.all()
            ],
            "total": int(orden.total),
            "creada_en": orden.creado_en.isoformat(),
        },
    }


def calcular_lineas(items):
    lineas = []
    total = 0
    puede_pagar = True

    for item in items:
        producto_id = item.get("producto_id")
        cantidad = item.get("cantidad", 0)

        try:
            producto = obtener_producto(producto_id)
        except ProductoNoEncontradoError:
            lineas.append({
                "producto_id": producto_id,
                "nombre": None,
                "precio_unitario": None,
                "cantidad": cantidad,
                "subtotal": 0,
                "problema": "no_existe",
            })
            puede_pagar = False
            continue

        stock_disponible = producto.get("stock_disponible", 0)
        problema = None
        if stock_disponible <= 0:
            problema = "agotado"
        elif cantidad > stock_disponible:
            problema = "stock_insuficiente"

        precio = producto.get("precio", 0)
        subtotal = precio * cantidad if not problema else 0

        lineas.append({
            "producto_id": producto_id,
            "nombre": producto.get("nombre"),
            "precio_unitario": precio,
            "cantidad": cantidad,
            "subtotal": subtotal,
            "problema": problema,
        })

        if problema:
            puede_pagar = False
        else:
            total += subtotal

    return lineas, total, puede_pagar


class CarritoCalcularView(APIView):
    permission_classes = []  # público, carrito anónimo
    authentication_classes = []

    def post(self, request):
        items = request.data.get("items", [])
        error = _validar_items(items)
        if error:
            return error

        try:
            lineas, total, puede_pagar = calcular_lineas(items)
        except CatalogoNoDisponibleError as exc:
            return Response(
                {"error": {"codigo": "catalogo_no_disponible", "mensaje": str(exc)}},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except RespuestaCatalogoInvalidaError as exc:
            return Response(
                {"error": {"codigo": "respuesta_catalogo_invalida", "mensaje": str(exc)}},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response({
            "moneda": "CLP",
            "lineas": lineas,
            "total": total,
            "puede_pagar": puede_pagar,
        })


class CheckoutView(APIView):
    permission_classes = [EsClienteActivo]

    def post(self, request):
        items = request.data.get("items", [])
        total_esperado = request.data.get("total_esperado")
        idempotency_key = request.headers.get("Idempotency-Key")

        if not idempotency_key:
            return Response(
                {"error": {"codigo": "validacion", "mensaje": "Falta la cabecera Idempotency-Key."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(idempotency_key) > 100:
            return _error_validacion(
                "Idempotency-Key",
                "La clave no puede superar los 100 caracteres.",
            )

        existente = Orden.objects.filter(idempotency_key=idempotency_key).first()
        if existente:
            if _validar_items(items) or not _coincide_con_orden(
                existente, request.user.id, items
            ):
                return _conflicto_idempotencia()
            return Response(self._serializar_orden(existente), status=status.HTTP_200_OK)

        error = _validar_items(items)
        if error:
            return error

        if total_esperado is not None and (
            type(total_esperado) is not int or total_esperado < 0
        ):
            return _error_validacion(
                "total_esperado",
                "Debe ser un total entero no negativo.",
            )

        try:
            lineas, total, puede_pagar = calcular_lineas(items)
        except CatalogoNoDisponibleError as exc:
            return Response(
                {"error": {"codigo": "catalogo_no_disponible", "mensaje": str(exc)}},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except RespuestaCatalogoInvalidaError as exc:
            return Response(
                {"error": {"codigo": "respuesta_catalogo_invalida", "mensaje": str(exc)}},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if not puede_pagar:
            return Response(
                {"error": {
                    "codigo": "carrito_inconsistente",
                    "mensaje": "Hay productos no disponibles.",
                    "carrito": {"moneda": "CLP", "lineas": lineas, "total": total, "puede_pagar": puede_pagar},
                }},
                status=status.HTTP_409_CONFLICT,
            )

        if total_esperado is not None and int(total_esperado) != int(total):
            return Response(
                {"error": {
                    "codigo": "precio_cambiado",
                    "mensaje": "El total del carrito cambió.",
                    "carrito": {"moneda": "CLP", "lineas": lineas, "total": total, "puede_pagar": puede_pagar},
                }},
                status=status.HTTP_409_CONFLICT,
            )

        orden_id = uuid.uuid4()
        reserva = inventario.OrdenReserva(
            id=orden_id,
            cliente_id=uuid.UUID(str(request.user.id)),
            lineas=tuple(
                inventario.LineaReserva(
                    producto_id=linea["producto_id"],
                    cantidad=linea["cantidad"],
                )
                for linea in lineas
            ),
        )
        try:
            respuesta_reserva = inventario.reservar(reserva)

        except inventario.InventarioNoDisponible as exc:
            causa = exc.__cause__

            codigo = "inventario_no_disponible"
            mensaje = "No se pudo apartar el stock."
            estado_http = status.HTTP_503_SERVICE_UNAVAILABLE

            if isinstance(causa, StockInsuficienteError):
                codigo = "stock_insuficiente"
                mensaje = "No hay stock suficiente."
                estado_http = status.HTTP_409_CONFLICT

            elif isinstance(causa, ProductoNoEncontradoError):
                codigo = "producto_no_disponible"
                mensaje = "Uno de los productos ya no está disponible."
                estado_http = status.HTTP_409_CONFLICT

            elif isinstance(causa, SolicitudInventarioInvalidaError):
                codigo = "solicitud_inventario_invalida"
                mensaje = "La solicitud de inventario fue rechazada."
                estado_http = status.HTTP_502_BAD_GATEWAY

            elif isinstance(causa, PermisoInventarioDenegadoError):
                codigo = "permiso_inventario_denegado"
                mensaje = "No se pudo autorizar la operación de inventario."

            elif isinstance(causa, RespuestaCatalogoInvalidaError):
                codigo = "respuesta_catalogo_invalida"
                mensaje = "Catálogo devolvió una respuesta inválida."
                estado_http = status.HTTP_502_BAD_GATEWAY

            return Response(
                {
                    "error": {
                        "codigo": codigo,
                        "mensaje": mensaje + " La orden no fue creada.",
                    }
                },
                status=estado_http,
            )

        precios_reservados = {}

        for item in respuesta_reserva["items"]:
            producto_id = item["producto_id"]
            precio = item.get("precio_unitario")

            if (
                type(precio) is not int
                or precio < 0
                or item.get("moneda") != "CLP"
            ):
                self._liberar_reserva_no_persistida(reserva)

                return Response(
                    {"error": {
                        "codigo": "respuesta_catalogo_invalida",
                        "mensaje": "La reserva contiene precios inválidos.",
                    }},
                    status=status.HTTP_502_BAD_GATEWAY,
                )

            precios_reservados[producto_id] = precio

        for linea in lineas:
            if precios_reservados.get(
                linea["producto_id"]
            ) != linea["precio_unitario"]:

                self._liberar_reserva_no_persistida(reserva)

                return Response(
                    {"error": {
                        "codigo": "precio_cambiado",
                        "mensaje": "El precio cambió. Actualice el carrito.",
                    }},
                    status=status.HTTP_409_CONFLICT,
                )

        try:
            with transaction.atomic():
                orden = Orden.objects.create(
                    id=orden_id,
                    cliente_id=request.user.id,
                    cliente_correo=getattr(request.user, "correo", "") or "",
                    estado="PENDIENTE_PAGO",
                    moneda="CLP",
                    total=Decimal(total),
                    idempotency_key=idempotency_key,
                    reserva_expira_en=timezone.now() + timedelta(minutes=15),
                )

                for linea in lineas:
                    DetalleOrden.objects.create(
                        orden=orden,
                        producto_id=linea["producto_id"],
                        nombre_producto=linea["nombre"] or "",
                        precio_unitario=Decimal(linea["precio_unitario"] or 0),
                        cantidad=linea["cantidad"],
                        subtotal=Decimal(linea["subtotal"]),
                    )
        except IntegrityError:
            self._liberar_reserva_no_persistida(reserva)
            existente = Orden.objects.filter(idempotency_key=idempotency_key).first()
            if existente is None:
                raise
            if not _coincide_con_orden(existente, request.user.id, items):
                return _conflicto_idempotencia()
            return Response(self._serializar_orden(existente), status=status.HTTP_200_OK)
        except DatabaseError:
            self._liberar_reserva_no_persistida(reserva)
            raise

        return Response(self._serializar_orden(orden), status=status.HTTP_201_CREATED)

    @staticmethod
    def _liberar_reserva_no_persistida(reserva):
        try:
            inventario.liberar(reserva)
        except Exception as exc:
            log.error(
                "No se pudo liberar reserva sin orden persistida %s: %s",
                reserva.id,
                type(exc).__name__,
            )

    def _serializar_orden(self, orden):
        return _serializar_orden(orden)


class ConsultarOrdenView(APIView):
    permission_classes = [EsClienteActivo]

    def get(self, request, orden_id):
        orden = (
            Orden.objects.filter(id=orden_id, cliente_id=request.user.id)
            .select_related("pago")
            .prefetch_related("lineas")
            .first()
        )
        if orden is None:
            return Response(
                {
                    "error": {
                        "codigo": "no_encontrada",
                        "mensaje": "Orden no encontrada.",
                    }
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(_serializar_orden(orden), status=status.HTTP_200_OK)
