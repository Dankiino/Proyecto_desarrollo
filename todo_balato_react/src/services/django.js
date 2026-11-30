const gestionUrl = import.meta.env.VITE_GESTION_API_URL || "http://127.0.0.1:8000/api";
const comercioUrl = import.meta.env.VITE_COMERCIO_API_URL || "http://127.0.0.1:8001/api";
const catalogoUrl = import.meta.env.VITE_CATALOGO_API_URL || "http://127.0.0.1:8002/api";

async function obtener(url, mensajeError, token) {
  let respuesta;
  try {
    respuesta = await fetch(url, token
      ? { headers: { Authorization: `Bearer ${token}` } }
      : undefined);
  } catch {
    throw new Error(mensajeError);
  }

  let resultado;
  try {
    resultado = await respuesta.json();
  } catch {
    throw new Error("El servicio devolvió una respuesta que no es JSON válido.");
  }

  if (!respuesta.ok) {
    throw new Error(resultado?.detail || resultado?.error?.mensaje || mensajeError);
  }

  return resultado;
}

async function enviar(url, datos, token, idempotencyKey, metodo = "POST") {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (idempotencyKey) headers["Idempotency-Key"] = idempotencyKey;

  let respuesta;
  try {
    respuesta = await fetch(url, {
      method: metodo,
      headers,
      body: JSON.stringify(datos),
    });
  } catch {
    throw new Error("No se pudo conectar con Django. Revisa que el servicio esté iniciado.");
  }

  let resultado = null;
  if (respuesta.status !== 204 && respuesta.status !== 205) {
    try {
      resultado = await respuesta.json();
    } catch {
      throw new Error("Django devolvió una respuesta que no es JSON válido.");
    }
  }

  if (!respuesta.ok) {
    const mensaje = resultado?.detail
      || resultado?.error?.mensaje
      || Object.values(resultado || {}).flat().join(" ")
      || "No se pudo completar la solicitud.";
    const error = new Error(mensaje);
    error.status = respuesta.status;
    error.codigo = resultado?.error?.codigo;
    error.datos = resultado;
    throw error;
  }

  return resultado;
}

const activacionesPorToken = new Map();

export const registro = (datos) => enviar(`${gestionUrl}/registro`, datos);
export const activarCuenta = (token) => {
  if (!activacionesPorToken.has(token)) {
    activacionesPorToken.set(token, enviar(`${gestionUrl}/activar`, { token }));
  }
  return activacionesPorToken.get(token);
};
export const reenviarActivacion = (correo) => enviar(`${gestionUrl}/activar/reenviar`, { correo });
export const solicitarRecuperacionPassword = (correo) => enviar(
  `${gestionUrl}/recuperar-password`,
  { correo },
);
export const restablecerPassword = (token, password) => enviar(
  `${gestionUrl}/restablecer-password`,
  { token, password },
);
export const login = (datos) => enviar(`${gestionUrl}/login`, datos);
export const miUsuario = async (token) => {
  let respuesta;
  try {
    respuesta = await fetch(`${gestionUrl}/usuarios/me`, {
      headers: { Authorization: `Bearer ${token}` },
    });
  } catch {
    throw new Error("No se pudo conectar con Django. Revisa que Gestión esté iniciado.");
  }

  const resultado = await respuesta.json();
  if (!respuesta.ok) throw new Error(resultado.detail || "No se pudo consultar la cuenta.");
  return resultado;
};
export const logout = (token, refresh) => enviar(
  `${gestionUrl}/logout`,
  { refresh },
  token,
);
export const calcularCarrito = (items) => enviar(`${comercioUrl}/carrito/calcular`, { items });
export const crearOrden = (items, total, token, idempotencyKey) => enviar(
  `${comercioUrl}/checkout`,
  { items, total_esperado: total },
  token,
  idempotencyKey,
);
export const obtenerOrden = (ordenId, token) => obtener(
  `${comercioUrl}/ordenes/${encodeURIComponent(ordenId)}`,
  "No se pudo consultar el estado de la orden.",
  token,
);
export const iniciarPago = (ordenId, token) => enviar(
  `${comercioUrl}/pagos/iniciar`,
  { orden_id: ordenId },
  token,
);

export const combinarCarrito = (items, token) => enviar(
  `${comercioUrl}/carrito/combinar`,
  { items },
  token,
);
export const guardarCantidad = (id, cantidad, token) => enviar(
  `${comercioUrl}/carrito/items/${encodeURIComponent(id)}`,
  { cantidad },
  token,
  undefined,
  "PUT",
);
export const quitarDelCarrito = (id, token) => enviar(
  `${comercioUrl}/carrito/items/${encodeURIComponent(id)}`,
  undefined,
  token,
  undefined,
  "DELETE",
);

export const obtenerCategoriasCatalogo = () => obtener(
  `${catalogoUrl}/categorias`,
  "No se pudieron cargar las categorías del catálogo.",
);

export const listarProductosCatalogo = ({ page = 1, pageSize = 20 } = {}) => obtener(
  `${catalogoUrl}/productos?page=${page}&page_size=${pageSize}`,
  "No se pudieron cargar los productos del catálogo.",
);

export const obtenerProductoCatalogo = (productoId) => obtener(
  `${catalogoUrl}/productos/${encodeURIComponent(productoId)}`,
  "No se pudo cargar el producto.",
);

