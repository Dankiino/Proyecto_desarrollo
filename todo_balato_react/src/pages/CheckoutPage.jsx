import { useState } from "react";
import Card from "../components/Card";
import Button from "../components/Button";
import { clp } from "../utils/formato";

const ESTADOS_ORDEN = {
  PENDIENTE_PAGO: {
    nombre: "Pendiente de pago",
    detalle: "La orden está guardada y espera el pago. Todavía no es una compra confirmada.",
  },
  CONFIRMACION_PENDIENTE: {
    nombre: "Confirmación pendiente",
    detalle: "El pago fue aprobado, pero Comercio aún confirma el inventario. La compra no está completada todavía.",
  },
  CONFIRMADA: {
    nombre: "Confirmada",
    detalle: "Comercio confirmó la orden.",
  },
  RECHAZADA: {
    nombre: "Rechazada",
    detalle: "El pago fue rechazado y la compra no se completó.",
  },
  CANCELADA: {
    nombre: "Cancelada",
    detalle: "La compra fue cancelada y no se completó.",
  },
  VENCIDA: {
    nombre: "Vencida",
    detalle: "La reserva venció y la orden no se completó.",
  },
  REVISION_REQUERIDA: {
    nombre: "En revisión",
    detalle: "Comercio detectó una inconsistencia. La orden requiere revisión y no debe considerarse completada.",
  },
};

const ESTADOS_PAGO = {
  PENDIENTE: "Pendiente",
  APROBADO: "Aprobado",
  RECHAZADO: "Rechazado",
  CANCELADO: "Cancelado",
  POR_VERIFICAR: "Por verificar",
  INCONSISTENTE: "Inconsistente",
};

export default function CheckoutPage({
  lineas,
  total,
  sesion,
  orden,
  puedePagar,
  onConfirmar,
  onConsultarEstado,
  onNavegar,
}) {
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(false);
  const [consultando, setConsultando] = useState(false);
  const [errorConsulta, setErrorConsulta] = useState("");

  const confirmar = async (evento) => {
    evento.preventDefault();
    setError("");
    setCargando(true);
    try {
      await onConfirmar();
    } catch (solicitudError) {
      setError(solicitudError.message);
    } finally {
      setCargando(false);
    }
  };

  if (orden) {
    const compraConfirmada =
      orden.estado === "CONFIRMADA" && orden.estado_pago === "APROBADO";
    const estadoOrden = ESTADOS_ORDEN[orden.estado] || {
      nombre: orden.estado || "Desconocido",
      detalle: "Consulta nuevamente el estado guardado por Comercio.",
    };
    const detalleEstado = orden.estado === "CONFIRMADA" && !compraConfirmada
      ? "La orden aparece confirmada, pero no tiene un pago aprobado asociado. Consulta su estado nuevamente."
      : estadoOrden.detalle;

    const actualizarEstado = async () => {
      setConsultando(true);
      setErrorConsulta("");
      try {
        await onConsultarEstado();
      } catch (solicitudError) {
        setErrorConsulta(solicitudError.message);
      } finally {
        setConsultando(false);
      }
    };

    return (
      <Card titulo={compraConfirmada ? "Compra confirmada" : "Estado de tu pedido"}>
        <p>Pedido {orden.id}</p>
        <p><strong>Estado:</strong> {estadoOrden.nombre}</p>
        <p>{detalleEstado}</p>
        <p>
          <strong>Estado del pago:</strong>{" "}
          {ESTADOS_PAGO[orden.estado_pago] || orden.estado_pago || "Sin pago iniciado"}
        </p>
        <p><strong>Fecha:</strong> {new Date(orden.creada_en).toLocaleString("es-CL")}</p>
        <h2>Resumen de la orden</h2>
        <ul className="checkout-list">
          {(orden.lineas || []).map((linea) => (
            <li key={linea.producto_id}>
              <span>{linea.cantidad}x {linea.nombre}</span>
              <strong>{clp(linea.subtotal)}</strong>
            </li>
          ))}
        </ul>
        <p><strong>Total:</strong> {clp(orden.total)} {orden.moneda}</p>
        {errorConsulta && <p role="alert">{errorConsulta}</p>}
        <p className="text-center">
          <Button
            label={consultando ? "Consultando..." : "Consultar estado en Comercio"}
            onClick={actualizarEstado}
            disabled={consultando || !sesion}
          />
        </p>
        <p className="text-center"><Button label="Seguir comprando" onClick={() => onNavegar("catalogo")} /></p>
      </Card>
    );
  }

  if (lineas.length === 0) {
    return (
      <Card titulo="Checkout">
        <p>No tienes productos en el carrito.</p>
        <p className="text-center"><Button label="Ver catálogo" onClick={() => onNavegar("catalogo")} /></p>
      </Card>
    );
  }

  return (
    <div className="checkout-grid">
      <Card titulo="1. Resumen del Pedido">
        <ul className="checkout-list">
          {lineas.map((l) => (
            <li key={l.id}>
              <span>{l.cantidad}x {l.nombre}</span>
              <strong>{clp(l.subtotal ?? l.precio * l.cantidad)}</strong>
            </li>
          ))}
        </ul>
        <hr className="divider" />
        <div className="checkout-total">
          <span>Total del pedido:</span>
          <span className="total-monto">{clp(total)}</span>
        </div>
      </Card>

      <Card titulo="2. Confirmar Pedido">
        {!sesion ? (
          <>
            <p>Debes iniciar sesión para confirmar el pedido.</p>
            <Button label="Iniciar sesión" onClick={() => onNavegar("cuenta")} />
          </>
        ) : (
          <form onSubmit={confirmar} className="auth-form">
            <p>El pedido quedará pendiente de pago. Esta versión no procesa pagos.</p>
            {error && <p role="alert">{error}</p>}
            <Button label={cargando ? "Creando pedido..." : `Crear pedido por ${clp(total)}`}
              disabled={!puedePagar || cargando}
              type="submit" />
          </form>
        )}
      </Card>
    </div>
  );
}
