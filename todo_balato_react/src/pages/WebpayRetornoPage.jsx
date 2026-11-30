import { useEffect, useRef, useState } from "react";
import Card from "../components/Card";
import Button from "../components/Button";

/**
 * Página que recibe el retorno de Webpay.
 *
 * Webpay redirige de vuelta al sitio con alguno de estos parámetros en la URL:
 *   - token_ws=<token>        → pago completado (aprobado o rechazado)
 *   - TBK_TOKEN=<token>       → el cliente canceló en Webpay
 *   - TBK_ORDEN_COMPRA + TBK_ID_SESION → tiempo agotado en Webpay
 *
 * Esta página llama a Comercio para confirmar el pago y luego redirige
 * al resultado. Nunca asume que el pago fue aprobado solo por el retorno.
 */
export default function WebpayRetornoPage({ sesion, onOrdenConfirmada, onNavegar }) {
  const [estado, setEstado] = useState("procesando"); // procesando | error
  const [mensajeError, setMensajeError] = useState("");
  const llamadaHecha = useRef(false);

  useEffect(() => {
    if (llamadaHecha.current) return;
    llamadaHecha.current = true;

    const params = new URLSearchParams(window.location.search);
    const tokenWs = params.get("token_ws");
    const tbkToken = params.get("TBK_TOKEN");

    // Limpiar la URL para que no quede el token en el historial.
    window.history.replaceState({}, "", "/retorno-webpay");

    // Cancelación explícita del cliente en Webpay.
    if (tbkToken && !tokenWs) {
      onOrdenConfirmada(null, "CANCELADA");
      return;
    }

    // Tiempo agotado (Webpay no entrega token_ws).
    if (!tokenWs) {
      onOrdenConfirmada(null, "VENCIDA");
      return;
    }

    // Confirmar con Comercio usando el token de Webpay.
    if (!sesion) {
      setMensajeError("Tu sesión venció mientras estabas en Webpay. Inicia sesión y consulta el estado de tu pedido.");
      setEstado("error");
      return;
    }

    import("../services/django").then(({ confirmarPago }) => {
      confirmarPago(tokenWs, sesion.access)
        .then((respuesta) => {
          onOrdenConfirmada(respuesta.orden);
        })
        .catch((error) => {
          setMensajeError(error.message || "No se pudo confirmar el pago con Comercio.");
          setEstado("error");
        });
    });
  }, [sesion, onOrdenConfirmada]);

  if (estado === "error") {
    return (
      <Card titulo="Error al confirmar el pago">
        <p role="alert">{mensajeError}</p>
        <p className="text-center">
          <Button label="Ir al inicio" onClick={() => onNavegar("inicio")} />
        </p>
      </Card>
    );
  }

  return (
    <Card titulo="Procesando tu pago">
      <p>Estamos confirmando tu pago con Comercio, por favor espera un momento…</p>
    </Card>
  );
}
