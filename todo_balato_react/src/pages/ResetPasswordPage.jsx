import { useState } from "react";
import Button from "../components/Button";
import Card from "../components/Card";
import Field from "../components/Field";
import { restablecerPassword, solicitarRecuperacionPassword } from "../services/django";

const MENSAJE_RECUPERACION =
  "Si el correo corresponde a una cuenta elegible, enviaremos un enlace.";
const MENSAJE_ENLACE_INVALIDO = "El enlace es inválido, venció o ya fue usado.";

export default function ResetPasswordPage({ token, onIrACuenta }) {
  const [password, setPassword] = useState("");
  const [confirmacion, setConfirmacion] = useState("");
  const [correo, setCorreo] = useState("");
  const [error, setError] = useState(token ? "" : "Este enlace no contiene un código válido.");
  const [mensaje, setMensaje] = useState("");
  const [estado, setEstado] = useState(token ? "formulario" : "enlace-invalido");
  const [cargando, setCargando] = useState(false);

  const enviarCambio = async (evento) => {
    evento.preventDefault();
    setError("");
    setMensaje("");

    if (password !== confirmacion) {
      setError("Las contraseñas no coinciden.");
      return;
    }

    setCargando(true);
    try {
      const resultado = await restablecerPassword(token, password);
      window.history.replaceState({}, "", window.location.pathname);
      setMensaje(resultado?.detail || "Contraseña actualizada.");
      setEstado("completado");
      setPassword("");
      setConfirmacion("");
    } catch (solicitudError) {
      setError(solicitudError.message);
      if (solicitudError.message === MENSAJE_ENLACE_INVALIDO) {
        setEstado("enlace-invalido");
      }
    } finally {
      setCargando(false);
    }
  };

  const solicitarEnlace = async (evento) => {
    evento.preventDefault();
    setError("");
    setMensaje("");
    setCargando(true);
    try {
      const resultado = await solicitarRecuperacionPassword(correo.trim());
      setMensaje(resultado?.detail || MENSAJE_RECUPERACION);
      setCorreo("");
    } catch (solicitudError) {
      setError(solicitudError.message);
    } finally {
      setCargando(false);
    }
  };

  return (
    <div className="pagina-angosta">
      <Card titulo={estado === "completado" ? "Contraseña restablecida" : "Restablecer Contraseña"}>
        {estado === "completado" && (
          <div className="auth-form text-center">
            <p role="status" className="auth-mensaje">{mensaje}</p>
            <Button label="Iniciar Sesión" onClick={onIrACuenta} />
          </div>
        )}

        {estado === "formulario" && (
          <>
            {error && <p role="alert">{error}</p>}
            <form onSubmit={enviarCambio} className="auth-form">
              <Field
                id="nueva-password"
                label="Nueva contraseña"
                type="password"
                autoComplete="new-password"
                required
                value={password}
                onChange={(evento) => setPassword(evento.target.value)}
              />
              <Field
                id="confirmar-password"
                label="Confirmar nueva contraseña"
                type="password"
                autoComplete="new-password"
                required
                value={confirmacion}
                onChange={(evento) => setConfirmacion(evento.target.value)}
              />
              <Button
                label={cargando ? "Guardando..." : "Cambiar contraseña"}
                type="submit"
                disabled={cargando}
              />
            </form>
          </>
        )}

        {estado === "enlace-invalido" && (
          <>
            {error && <p role="alert">{error}</p>}
            {mensaje && <p role="status" className="auth-mensaje">{mensaje}</p>}
            <form onSubmit={solicitarEnlace} className="auth-form">
              <p>Solicita un nuevo enlace de recuperación ingresando tu correo:</p>
              <Field
                id="correo-recuperacion"
                label="Correo Electrónico"
                type="email"
                autoComplete="email"
                required
                value={correo}
                onChange={(evento) => setCorreo(evento.target.value)}
              />
              <Button
                label={cargando ? "Enviando..." : "Enviar nuevo enlace"}
                type="submit"
                disabled={cargando}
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
