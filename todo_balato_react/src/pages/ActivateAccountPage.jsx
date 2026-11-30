import { useEffect, useState } from "react";
import Card from "../components/Card";
import Button from "../components/Button";
import Field from "../components/Field";
import { activarCuenta, reenviarActivacion } from "../services/django";

export default function ActivateAccountPage({ token, onIrACuenta }) {
  const [estado, setEstado] = useState(token ? "cargando" : "error");
  const [mensaje, setMensaje] = useState("");
  const [error, setError] = useState(token ? "" : "El enlace no contiene un código de activación válido.");
  const [correo, setCorreo] = useState("");
  const [reenviando, setReenviando] = useState(false);

  useEffect(() => {
    if (!token) return undefined;
    let vigente = true;

    activarCuenta(token)
      .then((res) => {
        if (!vigente) return;
        window.history.replaceState({}, "", "/");
        setMensaje(res?.detail || "Cuenta activada. Ya puedes iniciar sesión.");
        setEstado("listo");
      })
      .catch((err) => {
        if (!vigente) return;
        setError(err.message);
        setEstado("error");
      });

    return () => {
      vigente = false;
    };
  }, [token]);

  const solicitarNuevoEnlace = async (evento) => {
    evento.preventDefault();
    setMensaje("");
    setError("");
    setReenviando(true);
    try {
      const res = await reenviarActivacion(correo.trim());
      setMensaje(res?.detail || "Si el correo corresponde a una cuenta pendiente, enviaremos un nuevo enlace.");
      setCorreo("");
    } catch (err) {
      setError(err.message);
    } finally {
      setReenviando(false);
    }
  };

  return (
    <div className="pagina-angosta">
      <Card titulo="Activación de Cuenta">
        {estado === "cargando" && (
          <p role="status" className="text-center">Verificando enlace de activación...</p>
        )}

        {estado === "listo" && (
          <div className="auth-form text-center">
            <p role="status" className="auth-mensaje">{mensaje}</p>
            <Button label="Iniciar Sesión" onClick={onIrACuenta} />
          </div>
        )}

        {estado === "error" && (
          <>
            {error && <p role="alert">{error}</p>}
            {mensaje && <p role="status" className="auth-mensaje">{mensaje}</p>}
            <form onSubmit={solicitarNuevoEnlace} className="auth-form">
              <p>Si tu enlace venció, ingresa tu correo para recibir uno nuevo:</p>
              <Field
                id="correo-activacion"
                label="Correo Electrónico"
                type="email"
                required
                value={correo}
                onChange={(e) => setCorreo(e.target.value)}
              />
              <Button
                label={reenviando ? "Enviando..." : "Reenviar enlace de activación"}
                type="submit"
                disabled={reenviando}
              />
            </form>
            <div className="auth-links">
              <button type="button" onClick={onIrACuenta} className="btn-link">
                Volver a iniciar sesión
              </button>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}

