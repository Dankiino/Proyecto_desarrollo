import { useEffect, useState } from "react";
import Card from "../components/Card";
import Button from "../components/Button";
import Field from "../components/Field";
import { obtenerOrden } from "../services/django";

/**
 * Pantalla de resultado al volver de Webpay (/pago/resultado?orden=<id>).
 * Comercio ya procesó el retorno de Webpay y guardó el estado real en la orden.
 * Aquí se consulta GET /api/ordenes/<id>; nunca se asume aprobación solo por volver.
 */
export default function WebpayRetornoPage({
  ordenIdInicial,
  sesion,
  onLogin,
  onOrdenObtenida,
  onNavegar,
}) {
  const [ordenId] = useState(ordenIdInicial);
  const [consultando, setConsultando] = useState(Boolean(ordenIdInicial && sesion));
  const [error, setError] = useState("");
  const [correo, setCorreo] = useState("");
  const [password, setPassword] = useState("");
  const [iniciando, setIniciando] = useState(false);

  useEffect(() => {
    if (!ordenId || !sesion) return;

    let vigente = true;
    setConsultando(true);
    setError("");

    obtenerOrden(ordenId, sesion.access)
      .then((respuesta) => {
        if (vigente) onOrdenObtenida(respuesta.orden);
      })
      .catch((err) => {
        if (vigente) {
          setError(err.message || "No se pudo consultar el estado de la orden en Comercio.");
          setConsultando(false);
        }
      });

    return () => {
      vigente = false;
    };
  }, [ordenId, sesion, onOrdenObtenida]);

  const iniciarYConsultar = async (evento) => {
    evento.preventDefault();
    setError("");
    setIniciando(true);
    try {
      await onLogin({ correo, password });
    } catch (err) {
      setError(err.message || "No se pudo iniciar sesión.");
    } finally {
      setIniciando(false);
    }
  };

  if (!ordenId) {
    return (
      <Card titulo="Resultado del pago">
        <p role="alert">
          No se pudo identificar la orden al volver de Webpay. Revisa si tu compra se completó o vuelve a intentarlo desde el catálogo.
        </p>
        <p className="text-center">
          <Button label="Ir al catálogo" onClick={() => onNavegar("catalogo")} />
        </p>
      </Card>
    );
  }

  if (!sesion) {
    return (
      <Card titulo="Inicia sesión para ver el resultado">
        <p>
          Volviste de Webpay (pedido <strong>{ordenId}</strong>). Por seguridad, tu sesión en memoria se reinició al salir del sitio.
          Inicia sesión para consultar en Comercio el estado real de tu compra.
        </p>
        <form onSubmit={iniciarYConsultar} className="auth-form">
          <Field
            id="retorno-correo"
            label="Correo electrónico"
            type="email"
            value={correo}
            onChange={(e) => setCorreo(e.target.value)}
            required
          />
          <Field
            id="retorno-password"
            label="Contraseña"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          {error && <p role="alert">{error}</p>}
          <Button
            label={iniciando ? "Ingresando..." : "Iniciar sesión y consultar estado"}
            disabled={iniciando}
            type="submit"
          />
        </form>
      </Card>
    );
  }

  if (error) {
    return (
      <Card titulo="No se pudo consultar el pedido">
        <p role="alert">{error}</p>
        <p className="text-center">
          <Button label="Ir al catálogo" onClick={() => onNavegar("catalogo")} />
        </p>
      </Card>
    );
  }

  return (
    <Card titulo="Consultando resultado en Comercio">
      <p>{consultando ? "Verificando el estado real de tu pedido..." : "Cargando..."}</p>
    </Card>
  );
}
