"""Operaciones de inventario de Comercio mediante la API de Catálogo."""

from dataclasses import dataclass
from uuid import UUID
from . import catalogo_client

class InventarioNoDisponible(Exception):
    pass


@dataclass(frozen=True)
class LineaReserva:
    producto_id: str
    cantidad: int


@dataclass(frozen=True)
class OrdenReserva:
    id: UUID
    cliente_id: UUID
    lineas: tuple[LineaReserva, ...]

def _datos_reserva(orden):
    if isinstance(orden, OrdenReserva):
        lineas = orden.lineas
    else:
        lineas = orden.lineas.all()

    return {
        "orden_id": str(orden.id),
        "items": [
            {
                "producto_id": str(linea.producto_id),
                "cantidad": linea.cantidad,
            }
            for linea in lineas
        ],
    }


def _validar_reserva(respuesta, orden_id, estado):
    if (
        respuesta.get("orden_id") != str(orden_id)
        or respuesta.get("estado") != estado
    ):
        raise InventarioNoDisponible(
            f"Catálogo no confirmó el estado {estado} de la reserva."
        )

    return respuesta


def _agrupar_items(items):
    if not isinstance(items, list) or not items:
        raise InventarioNoDisponible(
            "La reserva no contiene productos válidos."
        )

    agrupados = {}

    for item in items:
        if not isinstance(item, dict):
            raise InventarioNoDisponible(
                "Producto de reserva inválido."
            )

        producto_id = item.get("producto_id")
        cantidad = item.get("cantidad")

        if (
            not isinstance(producto_id, str)
            or not producto_id.strip()
            or type(cantidad) is not int
            or cantidad <= 0
        ):
            raise InventarioNoDisponible(
                "Identificador o cantidad inválida."
            )

        producto_id = producto_id.strip()

        agrupados[producto_id] = (
            agrupados.get(producto_id, 0) + cantidad
        )

    return agrupados


def reservar(orden):
    """Reserva todas las líneas de una orden."""
    datos = _datos_reserva(orden)
    solicitados = _agrupar_items(datos["items"])

    try:
        respuesta = catalogo_client.crear_reserva(
            datos["orden_id"],
            datos["items"],
        )
    except catalogo_client.CatalogoError as exc:
        raise InventarioNoDisponible(str(exc)) from exc

    _validar_reserva(
        respuesta, orden.id, "RESERVADA"
    )

    reservados = _agrupar_items(
        respuesta.get("items")
    )

    if solicitados != reservados:
        raise InventarioNoDisponible(
            "Los productos reservados no coinciden "
            "con los productos solicitados."
        )

    return respuesta


def consolidar(orden):
    """Descuenta el stock físico y reservado."""
    try:
        respuesta = catalogo_client.confirmar_reserva(
            orden.id
        )
    except catalogo_client.CatalogoError as exc:
        raise InventarioNoDisponible(str(exc)) from exc

    return _validar_reserva(
        respuesta, orden.id, "CONFIRMADA"
    )


def liberar(orden):
    """Libera las unidades reservadas."""
    try:
        respuesta = catalogo_client.liberar_reserva(
            orden.id
        )
    except catalogo_client.CatalogoError as exc:
        raise InventarioNoDisponible(str(exc)) from exc

    return _validar_reserva(
        respuesta, orden.id, "LIBERADA"
    )
def verificar_reserva(orden):
    """Verifica que la orden tenga una reserva activa."""
    try:
        respuesta = catalogo_client.consultar_reserva(orden.id)
    except catalogo_client.CatalogoError as exc:
        raise InventarioNoDisponible(str(exc)) from exc

    _validar_reserva(respuesta, orden.id, "RESERVADA")

    datos = _datos_reserva(orden)

    solicitados = _agrupar_items(datos["items"])
    reservados = _agrupar_items(respuesta.get("items"))

    if solicitados != reservados:
        raise InventarioNoDisponible(
            "La reserva no coincide con los productos de la orden."
        )

    return respuesta