import requests
from django.conf import settings


class CatalogoError(Exception):
    """Error base al consultar el servicio de Catálogo."""


class ProductoNoEncontradoError(CatalogoError):
    """El producto no existe o no está disponible en Catálogo (404)."""


class RespuestaCatalogoInvalidaError(CatalogoError):
    """La respuesta de Catálogo no tiene JSON válido o campos esperados."""


class CatalogoNoDisponibleError(CatalogoError):
    """Catálogo no responde, excedió el timeout o devolvió error de servidor."""


class StockInsuficienteError(CatalogoError):
    """No hay stock suficiente para realizar la reserva."""


class SolicitudInventarioInvalidaError(CatalogoError):
    """Los datos enviados a inventario no son validos."""


class PermisoInventarioDenegadoError(CatalogoError):
    """Comercio no tiene permisos para operar el inventario."""


class ReservaNoEncontradaError(CatalogoError):
    """La reserva solicitada no existe."""


def _resolver_stock_disponible(data):
    if "stock_disponible" in data and data["stock_disponible"] is not None:
        return int(data["stock_disponible"])
    if "stock" in data and data["stock"] is not None:
        return int(data["stock"])
    if "stock_fisico" in data and data["stock_fisico"] is not None:
        fisico = int(data["stock_fisico"])
        reservado = int(data.get("stock_reservado", 0) or 0)
        return fisico - reservado
    raise RespuestaCatalogoInvalidaError("Falta información de stock en Catálogo.")


def obtener_producto(producto_id):
    base_url = settings.CATALOGO_API_URL.rstrip("/")
    url = f"{base_url}/productos/{producto_id}"

    try:
        response = requests.get(url, timeout=5)
    except requests.Timeout as exc:
        raise CatalogoNoDisponibleError("Timeout al consultar el servicio de Catálogo.") from exc
    except requests.RequestException as exc:
        raise CatalogoNoDisponibleError(f"No se pudo conectar con Catálogo: {exc}") from exc

    if response.status_code == 404:
        raise ProductoNoEncontradoError(f"Producto {producto_id} no encontrado en Catálogo.")

    if response.status_code >= 500 or response.status_code >= 400:
        raise CatalogoNoDisponibleError(
            f"Catálogo devolvió un estado HTTP no esperado ({response.status_code})."
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise RespuestaCatalogoInvalidaError("La respuesta de Catálogo no es un JSON válido.") from exc

    if not isinstance(data, dict):
        raise RespuestaCatalogoInvalidaError("La estructura JSON de Catálogo no es un objeto.")

    if "nombre" not in data or "precio" not in data:
        raise RespuestaCatalogoInvalidaError("Faltan campos mínimos (nombre o precio) en Catálogo.")

    stock_disponible = _resolver_stock_disponible(data)

    return {
        "identificador": data.get("id", data.get("identificador", producto_id)),
        "nombre": data["nombre"],
        "precio": data["precio"],
        "moneda": data.get("moneda", "CLP"),
        "estado": data.get("estado", "ACTIVO"),
        "stock_disponible": stock_disponible,
        "stock_fisico": data.get("stock_fisico", stock_disponible),
        "stock_reservado": data.get("stock_reservado", 0),
    }


def _solicitar_inventario(metodo, ruta, datos=None):
    base_url = settings.CATALOGO_API_URL.rstrip("/")
    url = f"{base_url}/{ruta.lstrip('/')}"

    token = settings.CATALOGO_SERVICIO_TOKEN

    if not token:
        raise PermisoInventarioDenegadoError(
            "No se ha configurado la credencial de Catalogo."
        )

    headers = {
        "X-Service-Token": token,
        "Accept": "application/json",
    }

    try:
        response = requests.request(
            method=metodo,
            url=url,
            json=datos,
            headers=headers,
            timeout=5,
            allow_redirects=False,
        )

    except requests.RequestException as exc:
        raise CatalogoNoDisponibleError(
            "No se pudo conectar con el inventario de Catalogo."
        ) from exc

    if response.status_code == 400:
        raise SolicitudInventarioInvalidaError(
            "Solicitud de inventario invalida."
        )

    if response.status_code in (401, 403):
        raise PermisoInventarioDenegadoError(
            "Acceso al inventario denegado."
        )

    if response.status_code >= 500:
        raise CatalogoNoDisponibleError(
            "El servicio de inventario no esta disponible."
        )

    if response.status_code in (404, 409):
        try:
            data = response.json()
        except ValueError:
            data = {}

        error = data.get("error", {}) if isinstance(data, dict) else {}

        if not isinstance(error, dict):
            error = {}

        codigo = error.get("codigo")
        mensaje = error.get("mensaje")

        if codigo == "stock_insuficiente" and response.status_code == 409:
            raise StockInsuficienteError(
                mensaje or "No hay stock suficiente."
            )

        if response.status_code == 404:
            if codigo == "producto_no_disponible":
                raise ProductoNoEncontradoError(
                    mensaje or "Producto no disponible."
                )

            raise ReservaNoEncontradaError(
                mensaje or "La reserva solicitada no existe."
            )

        raise CatalogoError(
            mensaje or "Conflicto en la operacion de inventario."
        )

    if not 200 <= response.status_code < 300:
        raise RespuestaCatalogoInvalidaError(
            f"Respuesta HTTP inesperada: {response.status_code}."
        )

    return response

def _leer_respuesta_inventario(response):
    try:
        data = response.json()
    except ValueError as exc:
        raise RespuestaCatalogoInvalidaError(
            "Inventario devolvió un JSON inválido."
        ) from exc

    if not isinstance(data, dict):
        raise RespuestaCatalogoInvalidaError(
            "La respuesta de inventario no es un objeto JSON."
        )

    return data


def consultar_productos(items):
    response = _solicitar_inventario(
        "POST",
        "interno/productos/consulta/",
        {"items": items},
    )

    data = _leer_respuesta_inventario(response)

    if not isinstance(data.get("results"), list):
        raise RespuestaCatalogoInvalidaError(
            "Faltan los resultados de la consulta."
        )

    return data["results"]


def crear_reserva(orden_id, items):
    response = _solicitar_inventario(
        "POST",
        "interno/reservas/",
        {
            "orden_id": str(orden_id),
            "items": items,
        },
    )

    return _leer_respuesta_inventario(response)


def consultar_reserva(orden_id):
    response = _solicitar_inventario(
        "GET",
        f"interno/reservas/{orden_id}/",
    )

    return _leer_respuesta_inventario(response)


def confirmar_reserva(orden_id):
    response = _solicitar_inventario(
        "POST",
        f"interno/reservas/{orden_id}/confirmar/",
    )

    return _leer_respuesta_inventario(response)


def liberar_reserva(orden_id):
    response = _solicitar_inventario(
        "POST",
        f"interno/reservas/{orden_id}/liberar/",
    )

    return _leer_respuesta_inventario(response)