import { useCallback, useEffect, useState } from "react";
import ProductCard from "../components/ProductCard";
import {
  listarProductosCatalogo,
  obtenerCategoriasCatalogo,
} from "../services/django";
import { clp } from "../utils/formato";

const PRECIO_MAX = 100000;
const PRODUCTOS_POR_PAGINA = 25;
const TAMANO_LOTE_API = 50;

export default function Catalog({
  categoriaInicial = "",
  busqueda = "",
  onAgregar,
  onVerProducto,
}) {
  const [categorias, setCategorias] = useState([]);
  const [productos, setProductos] = useState([]);
  const [seleccionadas, setSeleccionadas] = useState(
    categoriaInicial ? [categoriaInicial] : []
  );
  const [precioMax, setPrecioMax] = useState(PRECIO_MAX);
  const [paginacion, setPaginacion] = useState({ pagina: 1, clave: "" });
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");

  const cargarCatalogo = useCallback(async (sigueVigente = () => true) => {
    if (typeof sigueVigente !== "function") sigueVigente = () => true;
    if (!sigueVigente()) return;
    setCargando(true);
    setError("");

    try {
      const [catsData, primeraPagina] = await Promise.all([
        obtenerCategoriasCatalogo(),
        listarProductosCatalogo({ page: 1, pageSize: TAMANO_LOTE_API }),
      ]);
      if (!sigueVigente()) return;

      let acumulados = Array.isArray(primeraPagina?.results) ? primeraPagina.results : [];
      const totalRemoto = Number(primeraPagina?.count ?? acumulados.length);
      const paginasRemotas = Math.ceil(totalRemoto / TAMANO_LOTE_API);

      if (paginasRemotas > 1) {
        const restantes = await Promise.all(
          Array.from({ length: paginasRemotas - 1 }, (_, idx) =>
            listarProductosCatalogo({ page: idx + 2, pageSize: TAMANO_LOTE_API })
          )
        );
        if (!sigueVigente()) return;
        for (const lote of restantes) {
          if (Array.isArray(lote?.results)) {
            acumulados = acumulados.concat(lote.results);
          }
        }
      }

      setCategorias(Array.isArray(catsData?.results) ? catsData.results : []);
      setProductos(acumulados);
    } catch (err) {
      if (!sigueVigente()) return;
      setError(err?.message || "Error al cargar el catálogo.");
      setProductos([]);
    } finally {
      if (sigueVigente()) setCargando(false);
    }
  }, []);

  useEffect(() => {
    let vigente = true;
    Promise.resolve().then(() => cargarCatalogo(() => vigente));
    return () => {
      vigente = false;
    };
  }, [cargarCatalogo]);

  const alternar = (catId) =>
    setSeleccionadas((s) =>
      s.includes(catId) ? s.filter((x) => x !== catId) : [...s, catId]
    );

  const texto = (busqueda || "").trim().toLowerCase();
  const claveFiltros = `${seleccionadas.join(",")}|${precioMax}|${texto}`;

  const visibles = productos.filter((p) => {
    const prodCats = Array.isArray(p.categorias)
      ? p.categorias.map((c) => c.id || c)
      : [];

    const coincideCategoria =
      seleccionadas.length === 0 ||
      seleccionadas.some((id) => prodCats.includes(id));

    const coincidePrecio = Number(p.precio ?? 0) <= precioMax;
    const coincideTexto = (p.nombre || "").toLowerCase().includes(texto);

    return coincideCategoria && coincidePrecio && coincideTexto;
  });

  const totalPaginas = Math.max(1, Math.ceil(visibles.length / PRODUCTOS_POR_PAGINA));
  const paginaActual = Math.min(
    paginacion.clave === claveFiltros ? paginacion.pagina : 1,
    totalPaginas
  );
  const inicio = (paginaActual - 1) * PRODUCTOS_POR_PAGINA;
  const fin = Math.min(inicio + PRODUCTOS_POR_PAGINA, visibles.length);
  const productosPagina = visibles.slice(inicio, fin);

  const irAPagina = (nuevaPagina) => {
    setPaginacion({ pagina: nuevaPagina, clave: claveFiltros });
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const hayFiltrosActivos = seleccionadas.length > 0 || precioMax < PRECIO_MAX;

  return (
    <div className="catalogo">
      <aside className="filtros" aria-label="Filtros">
        <h2>Filtros</h2>

        <fieldset>
          <legend>Categoría</legend>

          {categorias.map((c) => (
            <label key={c.id}>
              <input
                type="checkbox"
                checked={seleccionadas.includes(c.id)}
                onChange={() => alternar(c.id)}
              />{" "}
              {c.nombre}
            </label>
          ))}
        </fieldset>

        <div className="filtros-precio">
          <label htmlFor="precio-max">
            Precio máximo: <strong>{clp(precioMax)}</strong>
          </label>

          <input
            id="precio-max"
            type="range"
            min="0"
            max={PRECIO_MAX}
            step="1000"
            value={precioMax}
            onChange={(e) => setPrecioMax(Number(e.target.value))}
          />

          <div className="filtros-rango">
            <span>{clp(0)}</span>
            <span>{clp(PRECIO_MAX)}</span>
          </div>
        </div>

        {hayFiltrosActivos && (
          <button
            type="button"
            className="btn-link"
            onClick={() => {
              setSeleccionadas([]);
              setPrecioMax(PRECIO_MAX);
            }}
          >
            Limpiar filtros
          </button>
        )}
      </aside>

      <section>
        <div className="catalogo-cabecera">
          <h1 className="titulo-seccion">Catálogo de Productos</h1>
          {!cargando && !error && visibles.length > 0 && (
            <span className="catalogo-resumen">
              Mostrando {inicio + 1}–{fin} de {visibles.length} productos
            </span>
          )}
        </div>

        {cargando && <p role="status">Cargando catálogo...</p>}

        {!cargando && error && (
          <div role="alert">
            <p>{error}</p>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => cargarCatalogo()}
            >
              Reintentar
            </button>
          </div>
        )}

        {!cargando && !error && visibles.length === 0 && (
          <p>No hay productos que coincidan con tu búsqueda.</p>
        )}

        {!cargando && !error && visibles.length > 0 && (
          <>
            <div className="productos-grid">
              {productosPagina.map((p) => (
                <ProductCard
                  key={p.id}
                  {...p}
                  onAgregarCarrito={onAgregar}
                  onVerDetalle={onVerProducto}
                />
              ))}
            </div>

            {totalPaginas > 1 && (
              <nav className="catalogo-paginacion" aria-label="Paginación de productos">
                <button
                  type="button"
                  className="paginacion-btn"
                  disabled={paginaActual <= 1}
                  onClick={() => irAPagina(paginaActual - 1)}
                >
                  Anterior
                </button>

                {Array.from({ length: totalPaginas }, (_, idx) => {
                  const numero = idx + 1;
                  const activa = numero === paginaActual;
                  return (
                    <button
                      key={numero}
                      type="button"
                      className={`paginacion-btn${activa ? " activa" : ""}`}
                      aria-current={activa ? "page" : undefined}
                      onClick={() => irAPagina(numero)}
                    >
                      {numero}
                    </button>
                  );
                })}

                <button
                  type="button"
                  className="paginacion-btn"
                  disabled={paginaActual >= totalPaginas}
                  onClick={() => irAPagina(paginaActual + 1)}
                >
                  Siguiente
                </button>
              </nav>
            )}
          </>
        )}
      </section>
    </div>
  );
}
