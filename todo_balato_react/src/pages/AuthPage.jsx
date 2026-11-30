import { useState } from "react";
import Card from "../components/Card";
import Button from "../components/Button";
import Field from "../components/Field";
import { reenviarActivacion, solicitarRecuperacionPassword } from "../services/django";

const TITULOS = {
  login: "Iniciar Sesión",
  registro: "Crear Cuenta",
  reenviar: "Reenviar Activación",
  recuperar: "Recuperar Contraseña",
};

export default function AuthPage({ sesion, onLogin, onRegistro, onLogout }) {
  const [vista, setVista] = useState("login");
  const [nombre, setNombre] = useState("");
  const [apellido, setApellido] = useState("");
  const [correo, setCorreo] = useState("");
  const [password, setPassword] = useState("");
  const [mensaje, setMensaje] = useState("");
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(false);

  const cambiarVista = (nuevaVista) => {
    setError("");
    setMensaje("");
    setVista(nuevaVista);
  };

  const enviar = async (evento) => {
    evento.preventDefault();
    setMensaje("");
    setError("");
    setCargando(true);

    try {
      if (vista === "login") {
        await onLogin({ correo, password });
      } else if (vista === "registro") {
        await onRegistro({ nombre, apellido, correo, password });
        setVista("login");
        setPassword("");
        setMensaje("Cuenta creada. Revisa tu correo para activarla antes de iniciar sesión.");
      } else if (vista === "reenviar") {
        const res = await reenviarActivacion(correo.trim());
        setMensaje(res?.detail || "Si el correo corresponde a una cuenta elegible, enviaremos un enlace.");
      } else if (vista === "recuperar") {
        const res = await solicitarRecuperacionPassword(correo.trim());
        setMensaje(res?.detail || "Si el correo corresponde a una cuenta elegible, enviaremos un enlace.");
        setCorreo("");
      }
    } catch (solicitudError) {
      setError(solicitudError.message);
    } finally {
      setCargando(false);
    }
  };

  if (sesion) {
    return (
      <div className="pagina-angosta">
        <Card titulo="Mi cuenta">
          <p>Sesión iniciada: {sesion.usuario.nombre} {sesion.usuario.apellido}</p>
          <p>{sesion.usuario.correo}</p>
          {error && <p role="alert">{error}</p>}
          <Button label="Cerrar sesión" onClick={async () => {
            setError("");
            try {
              await onLogout();
            } catch (solicitudError) {
              setError(solicitudError.message);
            }
          }} />
        </Card>
      </div>
    );
  }

  const etiquetaBoton = cargando
    ? "Enviando..."
    : vista === "login"
      ? "Ingresar"
      : vista === "registro"
        ? "Registrarse"
        : vista === "recuperar"
          ? "Enviar enlace de recuperación"
          : "Reenviar enlace";

  return (
    <div className="pagina-angosta">
      <Card titulo={TITULOS[vista]}>
        {mensaje && <p role="status" className="auth-mensaje">{mensaje}</p>}
        {error && <p role="alert">{error}</p>}

        <form onSubmit={enviar} className="auth-form">
          {vista === "registro" && (
            <>
              <Field id="nombre" label="Nombre" type="text" required value={nombre}
                onChange={(evento) => setNombre(evento.target.value)} />
              <Field id="apellido" label="Apellido" type="text" required value={apellido}
                onChange={(evento) => setApellido(evento.target.value)} />
            </>
          )}

          <Field id="correo" label="Correo Electrónico" type="email" required value={correo}
            onChange={(evento) => setCorreo(evento.target.value)} />

          {(vista === "login" || vista === "registro") && (
            <Field id="clave" label="Contraseña" type="password" required minLength={8}
              autoComplete={vista === "login" ? "current-password" : "new-password"} value={password}
              onChange={(evento) => setPassword(evento.target.value)} />
          )}

          <Button label={etiquetaBoton} type="submit" disabled={cargando} />
        </form>

        <div className="auth-links">
          {vista === "login" ? (
            <>
              <button type="button" onClick={() => cambiarVista("recuperar")} className="btn-link">
                ¿Olvidaste tu contraseña?
              </button>
              <button type="button" onClick={() => cambiarVista("reenviar")} className="btn-link">
                ¿No recibiste el enlace de activación?
              </button>
              <button type="button" onClick={() => cambiarVista("registro")} className="btn-link">
                ¿No tienes cuenta? Regístrate aquí
              </button>
            </>
          ) : (
            <button type="button" onClick={() => cambiarVista("login")} className="btn-link">
              Volver a iniciar sesión
            </button>
          )}
        </div>
      </Card>
    </div>
  );
}
