import { useState } from "react";
import Card from "../components/Card";
import Button from "../components/Button";
import { clp } from "../utils/formato";

const ESTADOS_ORDEN = {
  PENDIENTE_PAGO: {
    nombre: "Pendiente de pago",
    variante: "pendiente",
    detalle: "La orden está guardada y espera el pago. Todavía no es una compra confirmada.",
  },
  CONFIRMACION_PENDIENTE: {
    nombre: "Confirmación pendiente",
    variante: "pendiente",
    detalle: "El pago fue aprobado, pero Comercio aún confirma el inventario. La compra no está completada todavía.",
  },
  CONFIRMADA: {
    nombre: "Confirmada",
    variante: "exito",
    detalle: "Comercio confirmó la orden.",
  },
  RECHAZADA: {
    nombre: "Rechazada",
    variante: "error",
    detalle: "El pago fue rechazado y la compra no se completó.",
  },
  CANCELADA: {
    nombre: "Cancelada",
    variante: "advertencia",
    detalle: "La compra fue cancelada y no se completó.",
  },
  VENCIDA: {
    nombre: "Vencida",
    variante: "advertencia",
    detalle: "La reserva venció y la orden no se completó.",
  },
  REVISION_REQUERIDA: {
    nombre: "En revisión",
    variante: "advertencia",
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

export function redirigirAWebpay(url, token) {
  const form = document.createElement("form");
  form.method = "POST";
  form.action = url;
  const input = document.createElement("input");
  input.type = "hidden";
  input.name = "token_ws";
  input.value = token;
  form.appendChild(input);
  document.body.appendChild(form);
  form.submit();
}

export default function CheckoutPage({
  lineas,
  total,
  totalComercio,
  sesion,
  orden,
  puedePagar,
  enviando = false,
  onConfirmar,
  onReintentarPago,
  onConsultarEstado,
  onNavegar,
}) {
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(false);
  const [consultando, setConsultando] = useState(false);
  const [errorConsulta, setErrorConsulta] = useState("");
  const [confirmandoCambio, setConfirmandoCambio] = useState(false);

  const totalMostrado = totalComercio ?? total;
  const cambioPrecio = totalComercio != null && totalComercio !== total;
  const enviandoSolicitud = enviando || cargando;

  const confirmar = async (evento) => {
    evento.preventDefault();
    if (enviandoSolicitud) return;
    if (cambioPrecio && !confirmandoCambio) {
      setConfirmandoCambio(true);
      return;
    }
    setError("");
    setConfirmandoCambio(false);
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
      variante: "advertencia",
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
        <div className={`checkout-estado checkout-estado--${estadoOrden.variante}`}>
          <div>
            <strong>{estadoOrden.nombre}</strong>
            <p>{detalleEstado}</p>
          </div>
        </div>
        <dl className="checkout-dl">
          <dt>Pedido</dt>
          <dd>{orden.id}</dd>
          <dt>Estado del pago</dt>
          <dd>{ESTADOS_PAGO[orden.estado_pago] || orden.estado_pago || "Sin pago iniciado"}</dd>
          <dt>Fecha</dt>
          <dd>{new Date(orden.creada_en).toLocaleString("es-CL")}</dd>
        </dl>
        <h2>Resumen de la orden</h2>
        <ul className="checkout-list">
          {(orden.lineas || []).map((linea) => (
            <li key={linea.producto_id}>
              <span>{linea.cantidad}x {linea.nombre}</span>
              <strong>{clp(linea.subtotal)}</strong>
            </li>
          ))}
        </ul>
        <p className="checkout-total-final">
          <span>Total:</span>
          <strong className="total-monto">{clp(orden.total)} {orden.moneda}</strong>
        </p>
        {errorConsulta && <p role="alert">{errorConsulta}</p>}
        <div className="checkout-acciones">
          {orden.estado === "PENDIENTE_PAGO" && onReintentarPago && (
            <Button
              label={enviandoSolicitud ? "Redirigiendo..." : "Pagar con Webpay"}
              onClick={async () => {
                setErrorConsulta("");
                try {
                  await onReintentarPago();
                } catch (err) {
                  setErrorConsulta(err.message);
                }
              }}
              disabled={enviandoSolicitud || !sesion}
            />
          )}
          <Button
            label={consultando ? "Consultando..." : "Consultar estado en Comercio"}
            onClick={actualizarEstado}
            disabled={consultando || !sesion}
          />
          <Button label="Seguir comprando" onClick={() => onNavegar("catalogo")} />
        </div>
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
        {cambioPrecio ? (
          <div className="checkout-aviso-precio">
            <p>El precio cambió desde que abriste el carrito. Comercio calculó un nuevo total:</p>
            <div className="checkout-total">
              <span>Total anterior:</span>
              <span className="total-monto-tachado">{clp(total)}</span>
            </div>
            <div className="checkout-total">
              <span>Total actualizado:</span>
              <span className="total-monto">{clp(totalComercio)}</span>
            </div>
          </div>
        ) : (
          <div className="checkout-total">
            <span>Total del pedido:</span>
            <span className="total-monto">{clp(totalMostrado)}</span>
          </div>
        )}
      </Card>

      <Card titulo="2. Confirmar y Pagar">
        {!sesion ? (
          <>
            <p>Debes iniciar sesión para confirmar el pedido.</p>
            <Button label="Iniciar sesión" onClick={() => onNavegar("cuenta")} />
          </>
        ) : (
          <form onSubmit={confirmar} className="auth-form">
            {confirmandoCambio ? (
              <p role="alert" className="checkout-alerta-cambio">
                El total cambió a <strong>{clp(totalComercio)}</strong>. ¿Deseas continuar con el nuevo precio?
              </p>
            ) : (
              <p>Serás redirigido a Webpay para completar el pago de forma segura.</p>
            )}
            {error && <p role="alert">{error}</p>}
            <Button
              label={
                enviandoSolicitud
                  ? "Procesando..."
                  : confirmandoCambio
                  ? `Confirmar y pagar ${clp(totalComercio)}`
                  : `Pagar con Webpay ${clp(totalMostrado)}`
              }
              disabled={!puedePagar || enviandoSolicitud}
              type="submit"
            />
            {confirmandoCambio && (
              <button
                type="button"
                className="btn-link"
                onClick={() => setConfirmandoCambio(false)}
              >
                Cancelar
              </button>
            )}
          </form>
        )}
      </Card>
    </div>
  );
}
