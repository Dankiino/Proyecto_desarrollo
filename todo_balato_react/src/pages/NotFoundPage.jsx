import Card from "../components/Card";
import Button from "../components/Button";

export default function NotFoundPage({ onNavegar }) {
  return (
    <div className="pagina-angosta">
      <Card titulo="Página no encontrada">
        <p className="text-center">
          La ruta que ingresaste no existe o no está disponible.
        </p>
        <div className="auth-links">
          <Button label="Ir al inicio" onClick={() => onNavegar("inicio")} />
          <button
            type="button"
            className="btn-link"
            onClick={() => onNavegar("catalogo")}
          >
            Ver catálogo
          </button>
        </div>
      </Card>
    </div>
  );
}
