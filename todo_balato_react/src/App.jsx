import { useEffect, useRef, useState } from "react";
import Navbar from "./components/Navbar";
import Footer from "./components/Footer";
import Home from "./pages/Home";
import Catalog from "./pages/Catalog";
import CartPage from "./pages/CartPage";
import CheckoutPage from "./pages/CheckoutPage";
import WebpayRetornoPage from "./pages/WebpayRetornoPage";
import { redirigirAWebpay } from "./utils/webpay";
import AuthPage from "./pages/AuthPage";
import ActivateAccountPage from "./pages/ActivateAccountPage";
import ResetPasswordPage from "./pages/ResetPasswordPage";
import NotFoundPage from "./pages/NotFoundPage";
import QuienesSomos from "./pages/QuienesSomos";
import ProductDetail from "./pages/ProductDetail";
import {
  calcularCarrito,
  combinarCarrito,
  crearOrden,
  guardarCantidad,
  iniciarPago,
  login,
  logout,
  miUsuario,
  obtenerOrden,
  quitarDelCarrito,
  registro,
} from "./services/django";
import Contacto from "./pages/Contacto";
import { obtenerContenidosPublicos } from "./services/contenidos";
import { aplicarTema } from "./utils/tema";

const CLAVE_CARRITO_ANONIMO = "todo_balato_carrito_anonimo";

function leerCarritoAnonimo() {
  try {
    const guardado = JSON.parse(localStorage.getItem(CLAVE_CARRITO_ANONIMO));
    if (!Array.isArray(guardado)) return [];
    return guardado
      .filter(
        (item) => typeof item?.id === "string" && Number.isInteger(item.cantidad) && item.cantidad > 0,
      )
      .map(({ id, cantidad }) => ({ id, cantidad }));
  } catch {
    return [];
  }
}

const aCarritoReact = (items) =>
  items.map((item) => ({ id: item.producto_id, cantidad: item.cantidad }));

const RUTAS_SIMPLES = {
  "": "inicio",
  "/": "inicio",
  "/index.html": "inicio",
  "/catalogo": "catalogo",
  "/carrito": "carrito",
  "/pago": "pago",
  "/cuenta": "cuenta",
  "/contacto": "contacto",
  "/quienes-somos": "quienes-somos",
};

function leerRutaDesdeUbicacion() {
  const ruta = window.location.pathname.replace(/\/+$/, "");
  const params = new URLSearchParams(window.location.search);
  const token = params.get("token") || "";

  if (ruta in RUTAS_SIMPLES) {
    const pagina = RUTAS_SIMPLES[ruta];
    return {
      pagina,
      token: "",
      ordenId: "",
      productoId: "",
      categoria: pagina === "catalogo" ? params.get("categoria") || "" : "",
      busqueda: pagina === "catalogo" ? params.get("buscar") || "" : "",
    };
  }
  if (ruta.startsWith("/producto/")) {
    const id = decodeURIComponent(ruta.slice("/producto/".length));
    if (id && !id.includes("/")) {
      return { pagina: "producto", token: "", ordenId: "", productoId: id, categoria: "", busqueda: "" };
    }
  }
  if (ruta === "/activar") {
    return { pagina: "activar", token, ordenId: "", productoId: "", categoria: "", busqueda: "" };
  }
  if (ruta === "/restablecer-password") {
    return { pagina: "restablecer-password", token, ordenId: "", productoId: "", categoria: "", busqueda: "" };
  }
  if (ruta === "/pago/resultado" || ruta === "/retorno-webpay") {
    return { pagina: "pago-resultado", token: "", ordenId: params.get("orden") || "", productoId: "", categoria: "", busqueda: "" };
  }
  return { pagina: "no-encontrada", token: "", ordenId: "", productoId: "", categoria: "", busqueda: "" };
}

function construirUrl(destino, { cat = "", buscar = "", productoId = "" } = {}) {
  if (destino === "inicio") return "/";
  if (destino === "catalogo") {
    const params = new URLSearchParams();
    if (cat) params.set("categoria", cat);
    if (buscar) params.set("buscar", buscar);
    const qs = params.toString();
    return qs ? `/catalogo?${qs}` : "/catalogo";
  }
  if (destino === "producto" && productoId) {
    return `/producto/${encodeURIComponent(productoId)}`;
  }
  return `/${destino}`;
}

function actualizarHistorial(url, reemplazar = false) {
  const actual = window.location.pathname + window.location.search;
  if (actual === url) return;
  if (reemplazar) window.history.replaceState(null, "", url);
  else window.history.pushState(null, "", url);
}

export default function App() {
  const [rutaInicial] = useState(leerRutaDesdeUbicacion);
  const [pagina, setPagina] = useState(rutaInicial.pagina);
  const [productoId, setProductoId] = useState(rutaInicial.productoId);
  const [categoria, setCategoria] = useState(rutaInicial.categoria);
  const [busqueda, setBusqueda] = useState(rutaInicial.busqueda);
  const [carrito, setCarrito] = useState(leerCarritoAnonimo); // [{ id, cantidad }]
  const [sesion, setSesion] = useState(null);
  const [cotizacion, setCotizacion] = useState(null);
  const [errorCarrito, setErrorCarrito] = useState("");
  const [avisoCarrito, setAvisoCarrito] = useState(null);
  const [orden, setOrden] = useState(null);
  const [totalAnterior, setTotalAnterior] = useState(null);
  const [enviandoPago, setEnviandoPago] = useState(false);
  const [contenidos, setContenidos] = useState(null);
  const [cargandoContenidos, setCargandoContenidos] = useState(true);
  const [errorContenidos, setErrorContenidos] = useState("");
  const [intentoContenidos, setIntentoContenidos] = useState(0);
  const llaveOrden = useRef(null);

  useEffect(() => {
    let vigente = true;
    obtenerContenidosPublicos()
      .then((datos) => {
        if (!vigente) return;
        if (!datos || typeof datos !== "object") {
          setErrorContenidos("Gestión devolvió un formato inválido para los contenidos y el tema.");
          setContenidos(null);
          return;
        }
        if (datos.tema) aplicarTema(datos.tema);
        setContenidos(datos.paginas && typeof datos.paginas === "object" ? datos.paginas : {});
        setErrorContenidos("");
      })
      .catch((error) => {
        if (!vigente) return;
        setErrorContenidos(
          error?.message || "No se pudieron cargar los contenidos ni el tema desde Gestión.",
        );
        setContenidos(null);
      })
      .finally(() => {
        if (vigente) setCargandoContenidos(false);
      });
    return () => {
      vigente = false;
    };
  }, [intentoContenidos]);

  useEffect(() => {
    // Con sesión iniciada el carrito vive en Comercio, no en el navegador.
    if (sesion) return;
    try {
      const anonimo = carrito.map(({ id, cantidad }) => ({ id, cantidad }));
      localStorage.setItem(CLAVE_CARRITO_ANONIMO, JSON.stringify(anonimo));
    } catch {
      // Sin almacenamiento disponible: el carrito sigue funcionando en memoria.
    }
  }, [carrito, sesion]);

  useEffect(() => {
    if (carrito.length === 0) {
      return undefined;
    }

    let vigente = true;
    const items = carrito.map((item) => ({ producto_id: item.id, cantidad: item.cantidad }));

    calcularCarrito(items)
      .then((resultado) => {
        if (vigente) setCotizacion(resultado);
      })
      .catch((error) => {
        if (vigente) setErrorCarrito(error.message);
      });

    return () => {
      vigente = false;
    };
  }, [carrito]);

  useEffect(() => {
    const alCambiarHistorial = () => {
      const siguiente = leerRutaDesdeUbicacion();
      setPagina(siguiente.pagina);
      setProductoId(siguiente.productoId);
      setCategoria(siguiente.categoria);
      setBusqueda(siguiente.busqueda);
      window.scrollTo(0, 0);
    };
    window.addEventListener("popstate", alCambiarHistorial);
    return () => window.removeEventListener("popstate", alCambiarHistorial);
  }, []);

  const navegar = (destino, cat = "") => {
    const reemplazar = pagina === "activar" || pagina === "restablecer-password" || pagina === "pago-resultado";
    actualizarHistorial(construirUrl(destino, { cat }), reemplazar);
    if (destino === "pago" && carrito.length > 0) {
      setOrden(null);
      setTotalAnterior(null);
    }
    setCategoria(cat);
    setBusqueda("");
    setPagina(destino);
    window.scrollTo(0, 0);
  };

  const buscar = (texto) => {
    const limpio = texto.trim();
    actualizarHistorial(construirUrl("catalogo", { cat: categoria, buscar: limpio }), pagina === "catalogo");
    setBusqueda(texto);
    setPagina("catalogo");
  };

  useEffect(() => {
    if (!avisoCarrito) return;
    const temporizador = window.setTimeout(() => setAvisoCarrito(null), 4000);
    return () => window.clearTimeout(temporizador);
  }, [avisoCarrito]);

  const guardarEnComercio = async (id, cantidad) => {
    try {
      const guardado = cantidad > 0
        ? await guardarCantidad(id, cantidad, sesion.access)
        : await quitarDelCarrito(id, sesion.access);
      setCarrito(aCarritoReact(guardado.items));
      return true;
    } catch (error) {
      setErrorCarrito(error.message);
      return false;
    }
  };

  const cantidadActual = (id) => carrito.find((i) => i.id === id)?.cantidad ?? 0;

  const agregar = async (id, producto) => {
    setCotizacion(null);
    setErrorCarrito("");
    setOrden(null);
    llaveOrden.current = null;
    if (sesion) {
      const guardado = await guardarEnComercio(id, cantidadActual(id) + 1);
      setAvisoCarrito({ exito: guardado });
      return;
    }
    setCarrito((c) =>
      c.some((i) => i.id === id)
        ? c.map((i) => (
          i.id === id
            ? { ...i, cantidad: i.cantidad + 1, producto: producto || i.producto }
            : i
        ))
        : [...c, { id, cantidad: 1, producto }]
    );
    setAvisoCarrito({ exito: true });
  };

  const cambiarCantidad = (id, delta) => {
    setCotizacion(null);
    setErrorCarrito("");
    setOrden(null);
    if (sesion) {
      guardarEnComercio(id, Math.max(cantidadActual(id) + delta, 0));
      return;
    }
    setCarrito((c) =>
      c.map((i) => (i.id === id ? { ...i, cantidad: i.cantidad + delta } : i)).filter((i) => i.cantidad > 0)
    );
  };

  const quitar = (id) => {
    setCotizacion(null);
    setErrorCarrito("");
    setOrden(null);
    if (sesion) {
      guardarEnComercio(id, 0);
      return;
    }
    setCarrito((c) => c.filter((i) => i.id !== id));
  };

  const lineas = carrito.map((item) => {
    const producto = item.producto || {};
    const calculada = cotizacion?.lineas?.find((linea) => linea.producto_id === item.id);
    return {
      ...producto,
      id: item.id,
      cantidad: item.cantidad,
      nombre: calculada ? calculada.nombre : (producto.nombre || "Producto"),
      precio: calculada ? calculada.precio_unitario : producto.precio,
      subtotal: calculada?.subtotal,
      problema: calculada?.problema,
    };
  });
  const total = cotizacion?.total ?? lineas.reduce((suma, linea) => suma + (linea.precio ?? 0) * linea.cantidad, 0);
  const cantidadCarrito = carrito.reduce((suma, i) => suma + i.cantidad, 0);

  const verProducto = (id) => {
    actualizarHistorial(construirUrl("producto", { productoId: id }));
    setProductoId(id);
    setPagina("producto");
    window.scrollTo(0, 0);
  };

  const iniciarSesion = async (datos, destino = "carrito") => {
    const tokens = await login(datos);
    const usuario = await miUsuario(tokens.access);
    if (usuario?.rol === "ADMIN") {
      window.location.assign("/admin");
      return;
    }
    const anonimo = carrito.map((item) => ({ producto_id: item.id, cantidad: item.cantidad }));
    const guardado = await combinarCarrito(anonimo, tokens.access);
    try {
      localStorage.removeItem(CLAVE_CARRITO_ANONIMO);
    } catch {
      // Sin almacenamiento disponible: no hay nada que borrar.
    }
    setCotizacion(null);
    setErrorCarrito("");
    setCarrito(aCarritoReact(guardado.items));
    setSesion({ ...tokens, usuario });
    if (destino) {
      actualizarHistorial(construirUrl(destino));
      setPagina(destino);
    }
  };

  const crearCuenta = async (datos) => {
    await registro(datos);
  };

  const cerrarSesion = async () => {
    await logout(sesion.access, sesion.refresh);
    setSesion(null);
    setCarrito([]);
    setCotizacion(null);
    setErrorCarrito("");
  };

  const confirmarOrden = async () => {
    if (enviandoPago) return;
    setEnviandoPago(true);
    try {
      const items = carrito.map((item) => ({ producto_id: item.id, cantidad: item.cantidad }));
      llaveOrden.current ||= crypto.randomUUID();
      let respuesta;
      try {
        respuesta = await crearOrden(items, cotizacion.total, sesion.access, llaveOrden.current);
      } catch (err) {
        if (err.codigo === "precio_cambiado" && err.datos?.error?.carrito) {
          setTotalAnterior(cotizacion?.total ?? total);
          setCotizacion(err.datos.error.carrito);
          llaveOrden.current = null;
        }
        throw err;
      }

      setTotalAnterior(null);
      setOrden(respuesta.orden);
      llaveOrden.current = null;

      const pago = await iniciarPago(respuesta.orden.id, sesion.access);
      if (pago?.url && pago?.token_ws) {
        await Promise.allSettled(carrito.map((item) => quitarDelCarrito(item.id, sesion.access)));
        setCarrito([]);
        redirigirAWebpay(pago.url, pago.token_ws);
        return;
      }

      // El pedido ya se creó: se vacía también el carrito guardado en Comercio.
      await Promise.allSettled(carrito.map((item) => quitarDelCarrito(item.id, sesion.access)));
      setCarrito([]);
    } finally {
      setEnviandoPago(false);
    }
  };

  const reintentarPagoOrden = async () => {
    if (!orden?.id || !sesion || enviandoPago) return;
    setEnviandoPago(true);
    try {
      const pago = await iniciarPago(orden.id, sesion.access);
      if (pago?.url && pago?.token_ws) {
        redirigirAWebpay(pago.url, pago.token_ws);
      }
    } finally {
      setEnviandoPago(false);
    }
  };

  const consultarEstadoOrden = async () => {
    const respuesta = await obtenerOrden(orden.id, sesion.access);
    setOrden(respuesta.orden);
  };

  const recibirResultadoWebpay = (ordenObtenida) => {
    setOrden(ordenObtenida);
    setCarrito([]);
    setCotizacion(null);
    llaveOrden.current = null;
    actualizarHistorial("/pago", true);
    setPagina("pago");
    window.scrollTo(0, 0);
  };

  return (
    <>
      <Navbar
        pagina={pagina}
        onNavegar={navegar}
        cantidadCarrito={cantidadCarrito}
        busqueda={busqueda}
        onBuscar={buscar}
      />

      <main className="contenido">

        {pagina === "inicio" && (
          <Home
            contenidos={contenidos?.inicio}
            cargandoContenidos={cargandoContenidos}
            errorContenidos={errorContenidos}
            onReintentarContenidos={() => {
              setErrorContenidos("");
              setCargandoContenidos(true);
              setIntentoContenidos((actual) => actual + 1);
            }}
            onNavegar={navegar}
            onAgregar={agregar}
            onVerProducto={verProducto}
          />
        )}

        {pagina === "quienes-somos" && (
          <QuienesSomos
            contenidos={contenidos?.["quienes-somos"]}
            onNavegar={navegar}
          />
        )}

        {pagina === "catalogo" && (
          <Catalog
            key={categoria}
            categoriaInicial={categoria}
            busqueda={busqueda}
            onAgregar={agregar}
            onVerProducto={verProducto}
          />
        )}

        {pagina === "producto" && (
          <ProductDetail
            productoId={productoId}
            onVolver={() => navegar("catalogo")}
            onAgregar={agregar}
          />
        )}



        {pagina === "carrito" && (
          <CartPage
            lineas={lineas}
            total={total}
            cargando={Boolean(carrito.length && !cotizacion && !errorCarrito)}
            error={errorCarrito}
            puedePagar={Boolean(cotizacion?.puede_pagar)}
            onCambiar={cambiarCantidad}
            onQuitar={quitar}
            onNavegar={navegar}
          />
        )}
        {pagina === "pago" && (
          <CheckoutPage
            lineas={lineas}
            total={totalAnterior ?? total}
            totalComercio={cotizacion?.total ?? null}
            sesion={sesion}
            orden={orden}
            puedePagar={Boolean(cotizacion?.puede_pagar)}
            enviando={enviandoPago}
            onConfirmar={confirmarOrden}
            onCancelarCambio={() => setTotalAnterior(null)}
            onReintentarPago={reintentarPagoOrden}
            onConsultarEstado={consultarEstadoOrden}
            onNavegar={navegar}
          />
        )}
        {pagina === "pago-resultado" && (
          <WebpayRetornoPage
            ordenIdInicial={rutaInicial.ordenId}
            sesion={sesion}
            onLogin={(datos) => iniciarSesion(datos, null)}
            onOrdenObtenida={recibirResultadoWebpay}
            onNavegar={navegar}
          />
        )}
        {pagina === "cuenta" && (
          <AuthPage
            sesion={sesion}
            onLogin={iniciarSesion}
            onRegistro={crearCuenta}
            onLogout={cerrarSesion}
          />
        )}
        {pagina === "activar" && (
          <ActivateAccountPage
            token={rutaInicial.token}
            onIrACuenta={() => navegar("cuenta")}
          />
        )}
        {pagina === "restablecer-password" && (
          <ResetPasswordPage
            token={rutaInicial.token}
            onIrACuenta={() => navegar("cuenta")}
          />
        )}
        {pagina === "contacto" && <Contacto contenidos={contenidos?.contacto} />}
        {pagina === "no-encontrada" && <NotFoundPage onNavegar={navegar} />}
      </main>

      <Footer onNavegar={navegar} />
      <div className="aviso-carrito" role="status" aria-atomic="true">
        {avisoCarrito && (
          <p className={avisoCarrito.exito ? undefined : "aviso-carrito-error"}>
            <span aria-hidden="true">{avisoCarrito.exito ? "✓" : "!"}</span>
            {avisoCarrito.exito ? "Producto añadido al carrito" : "No se pudo añadir el producto al carrito"}
          </p>
        )}
      </div>
    </>
  );
}
