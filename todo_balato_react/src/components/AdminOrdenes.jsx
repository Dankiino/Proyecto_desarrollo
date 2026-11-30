import { useCallback, useEffect, useRef, useState } from "react";
import "./AdminOrdenes.css";

const API = import.meta.env.VITE_COMERCIO_API_URL || "http://127.0.0.1:8001/api";
const soloLectura = import.meta.env.VITE_PEDIDOS_SOLO_LECTURA === "true";
const inicial = { estado: "", desde: "", hasta: "", solo_atencion: true };
const estados = {
    PENDIENTE_PAGO: "Pendiente de pago",
    CONFIRMACION_PENDIENTE: "Confirmación pendiente",
    REVISION_REQUERIDA: "Revisión requerida",
    CONFIRMADA: "Confirmada",
    RECHAZADA: "Rechazada",
    CANCELADA: "Cancelada",
    VENCIDA: "Vencida",
};
const estadosPago = {
    PENDIENTE: "Pendiente",
    APROBADO: "Aprobado por Webpay",
    RECHAZADO: "Rechazado",
    CANCELADO: "Cancelado",
    POR_VERIFICAR: "Por verificar",
    INCONSISTENTE: "Inconsistente",
};
const resultados = {
    VENCIDA_LIBERADA: "Pedido vencido",
    CONFIRMADA_TARDIA: "Pedido confirmado tras la revisión",
    RECHAZADA_CERRADA: "Pedido rechazado",
    CANCELADA_CERRADA: "Pedido cancelado",
    REVISION_MANUAL: "Requiere revisión manual",
    SIN_CAMBIOS: "El pedido conserva su estado",
    ERROR: "No se pudo completar la revisión",
};

const fecha = (valor) => valor ? new Date(valor).toLocaleString("es-CL", { timeZone: "UTC" }) + " UTC" : "—";
const monto = (valor, currency) => new Intl.NumberFormat("es-CL", {
    style: "currency", currency, maximumFractionDigits: 0,
}).format(valor);

function EstadosPedido({ orden }) {
    const estadoPago = orden.pago?.estado;
    return (
        <dl className="pedidos-estados">
            <div>
                <dt>Estado del pedido</dt>
                <dd><span className="pedidos-estado" data-estado={orden.estado}>
                    {estados[orden.estado] ?? orden.estado}
                </span></dd>
            </div>
            <div>
                <dt>Estado del pago</dt>
                <dd><span className="pedidos-estado" data-estado={estadoPago}>
                    {estadoPago ? estadosPago[estadoPago] ?? estadoPago : "Sin pago registrado"}
                </span></dd>
            </div>
        </dl>
    );
}

export default function AdminOrdenes({ token, onAccesoDenegado }) {
    const [filtros, setFiltros] = useState(inicial);
    const [pagina, setPagina] = useState(null);
    const [detalle, setDetalle] = useState(null);
    const [operacionActiva, setOperacionActiva] = useState(null);
    const revisando = operacionActiva === "revision";
    const ocupado = operacionActiva !== null;
    const [resultadoActual, setResultadoActual] = useState(null);
    const [errorRevision, setErrorRevision] = useState("");
    const [error, setError] = useState("");
    const panelDetalle = useRef(null);
    const denegar = useRef(onAccesoDenegado);
    useEffect(() => { denegar.current = onAccesoDenegado; }, [onAccesoDenegado]);

    const solicitar = useCallback(async (ruta, method = "GET", signal) => {
        const respuesta = await fetch(API + "/admin/ordenes" + ruta, {
            method, signal, headers: { Authorization: "Bearer " + token },
        });
        if (respuesta.status === 401 || respuesta.status === 403) {
            denegar.current("La sesión expiró o la cuenta perdió el acceso administrativo.");
            throw new Error("Acceso denegado.");
        }
        if (respuesta.status === 404) throw new Error("El pedido o la página no existe.");
        if (respuesta.status === 400) throw new Error("Revisa el estado y el rango de fechas.");
        if (!respuesta.ok) throw new Error("Comercio no pudo completar la solicitud.");
        return respuesta.json();
    }, [token]);

    const listar = useCallback(async (valores, numero, signal) => {
        const params = new URLSearchParams({ page: numero, solo_atencion: valores.solo_atencion });
        for (const campo of ["estado", "desde", "hasta"]) {
            if (valores[campo]) params.set(campo, valores[campo]);
        }
        const datos = await solicitar("?" + params, "GET", signal);
        return { ...datos, numero, filtros: valores };
    }, [solicitar]);

    useEffect(() => {
        const control = new AbortController();
        listar(inicial, 1, control.signal)
            .then((datos) => {
                if (!control.signal.aborted) setPagina(datos);
            })
            .catch((e) => {
                if (!control.signal.aborted) setError(e.message);
            });
        return () => control.abort();
    }, [listar]);

    const detalleId = detalle?.id;
    const revisionFecha = detalle?.ultima_revision?.ejecutado_en;
    useEffect(() => {
        if (detalleId) panelDetalle.current?.focus();
    }, [detalleId, revisionFecha]);

    async function ejecutar(operacion, tipo = "consulta") {
        setOperacionActiva(tipo);
        setError("");
        try {
            await operacion();
        } catch (e) {
            if (tipo === "revision") setErrorRevision(e.message);
            else setError(e.message);
        } finally {
            setOperacionActiva(null);
        }
    }

    function cambiarPagina(valores, numero) {
        setDetalle(null);
        ejecutar(async () => setPagina(await listar(valores, numero)));
    }

    async function revisar() {
        setResultadoActual(null);
        setErrorRevision("");
        const { orden, revision } = await solicitar("/" + detalle.id + "/revision", "POST");
        try {
            setPagina(await listar(pagina.filtros, 1));
        } catch {
            setErrorRevision("La revisión quedó registrada. No se pudo actualizar el listado.");
        } finally {
            setDetalle(orden);
            setResultadoActual(revision.resultado);
        }
    }

    const ultimaRevision = detalle?.ultima_revision;
    const pagoAprobado = detalle?.pago?.estado === "APROBADO";

    return (
        <section className="pedidos-admin">
            <div className="pedidos-titulo">
                <h2>Pedidos y pagos</h2>
                {pagina && <span>{pagina.count} {pagina.count === 1 ? "pedido" : "pedidos"}</span>}
            </div>
            {soloLectura && <p className="pedidos-aviso">
                Vista de solo lectura conectada a Comercio. Puedes consultar los pedidos guardados.
            </p>}
            <form className="admin-form" onSubmit={(e) => {
                e.preventDefault();
                cambiarPagina(filtros, 1);
            }}>
                <fieldset disabled={ocupado || (!pagina && !error)}>
                    <legend>Filtros</legend>
                    <label>
                        Estado
                        <select value={filtros.estado}
                            onChange={(e) => setFiltros({ ...filtros, estado: e.target.value })}>
                            <option value="">Todos los estados</option>
                            {Object.entries(estados).map(([id, nombre]) => (
                                <option key={id} value={id}>{nombre}</option>
                            ))}
                        </select>
                    </label>
                    <label>
                        Desde (UTC)
                        <input type="date" value={filtros.desde} max={filtros.hasta || undefined}
                            onChange={(e) => setFiltros({ ...filtros, desde: e.target.value })} />
                    </label>
                    <label>
                        Hasta (UTC)
                        <input type="date" value={filtros.hasta} min={filtros.desde || undefined}
                            onChange={(e) => setFiltros({ ...filtros, hasta: e.target.value })} />
                    </label>
                    <label>
                        Alcance
                        <select value={String(filtros.solo_atencion)}
                            onChange={(e) => setFiltros({ ...filtros, solo_atencion: e.target.value === "true" })}>
                            <option value="true">Solo pedidos que requieren atención</option>
                            <option value="false">Todos los pedidos</option>
                        </select>
                    </label>
                    <button type="submit">Aplicar filtros</button>
                </fieldset>
            </form>

            {error && <p role="alert" className="admin-error">{error}</p>}
            {((ocupado && !revisando) || (!pagina && !error)) && <p role="status">Consultando Comercio…</p>}
            {pagina?.results.length === 0 && <p>No hay pedidos para estos filtros.</p>}
            {detalle && (
                <section ref={panelDetalle} tabIndex={-1} aria-label="Detalle del pedido"
                    className="pedidos-tarjeta pedidos-detalle">
                    <header className="pedidos-cabecera">
                        <div>
                            <h3>Detalle del pedido</h3>
                            <p className="pedidos-id">{detalle.id}</p>
                        </div>
                        <button type="button" disabled={ocupado} onClick={() => setDetalle(null)}>Cerrar detalle</button>
                    </header>
                    <EstadosPedido orden={detalle} />
                    <div className="pedidos-datos">
                        <section>
                            <h4>Cliente</h4>
                            <dl>
                                <div><dt>ID del cliente</dt><dd>{detalle.cliente_id}</dd></div>
                                <div><dt>Correo guardado</dt><dd>{detalle.cliente_correo || "Sin correo registrado"}</dd></div>
                            </dl>
                        </section>
                        <section>
                            <h4>Fechas del pedido</h4>
                            <dl>
                                <div><dt>Creado</dt><dd>{fecha(detalle.creado_en)}</dd></div>
                                <div><dt>Última actualización</dt><dd>{fecha(detalle.actualizado_en)}</dd></div>
                                <div><dt>Vencimiento de reserva</dt><dd>{fecha(detalle.reserva_expira_en)}</dd></div>
                                <div><dt>Confirmación del pedido</dt><dd>{fecha(detalle.confirmada_en)}</dd></div>
                            </dl>
                        </section>
                    </div>
                    <section className="pedidos-productos">
                        <h4>Productos del pedido</h4>
                        <div className="pedidos-tabla">
                            <table>
                                <thead><tr><th scope="col">Producto</th><th scope="col">Cantidad</th>
                                    <th scope="col">Precio unitario</th><th scope="col">Subtotal</th></tr></thead>
                                <tbody>{detalle.lineas.map((linea) => (
                                    <tr key={linea.id}>
                                        <th scope="row">{linea.nombre_producto}</th><td>{linea.cantidad}</td>
                                        <td>{monto(linea.precio_unitario, detalle.moneda)}</td>
                                        <td>{monto(linea.subtotal, detalle.moneda)}</td>
                                    </tr>
                                ))}</tbody>
                            </table>
                        </div>
                        {!detalle.lineas.length && <p>No hay productos guardados en este pedido.</p>}
                        <p className="pedidos-total">Total del pedido <strong>{monto(detalle.total, detalle.moneda)}</strong></p>
                    </section>
                    <section className="pedidos-pago">
                        <h4>Pago y revisión</h4>
                        {detalle.pago ? (
                            <dl>
                                <div><dt>Proveedor</dt><dd>{detalle.pago.proveedor === "webpay_plus" ? "Webpay Plus" : detalle.pago.proveedor}</dd></div>
                                <div><dt>Referencia en Webpay</dt><dd>{detalle.pago.buy_order || "Sin referencia guardada"}</dd></div>
                                <div><dt>Registrado</dt><dd>{fecha(detalle.pago.creado_en)}</dd></div>
                                <div><dt>Última actualización del pago</dt><dd>{fecha(detalle.pago.actualizado_en)}</dd></div>
                                <div><dt>Monto verificado</dt><dd>{detalle.pago.monto_verificado == null ? "Pendiente de verificación" :
                                    monto(detalle.pago.monto_verificado, detalle.pago.moneda_verificada || detalle.moneda)}</dd></div>
                            </dl>
                        ) : <p>Sin pago registrado.</p>}
                        <div className="pedidos-accion">
                            <p id="ayuda-revision-pago">
                                {soloLectura ? "La revisión está deshabilitada en esta vista de solo lectura." :
                                    pagoAprobado ? "Webpay ya aprobó el pago. Comercio comprueba si el pedido puede quedar confirmado." :
                                        "Comercio consulta el resultado de Webpay cuando corresponde y confirma el pedido si el pago y la reserva son válidos."}
                            </p>
                            <button type="button" disabled={ocupado || soloLectura} aria-describedby="ayuda-revision-pago"
                                onClick={() => ejecutar(revisar, "revision")}>
                                {revisando ? "Comprobando…" : pagoAprobado ? "Comprobar confirmación del pedido" : "Comprobar pago y pedido"}
                            </button>
                            <div role="status">
                                {revisando ? "Consultando el estado en Comercio…" : ultimaRevision && (
                                    <div className="pedidos-resultado">
                                        <strong>{resultadoActual ? "Resultado de la revisión" : "Última revisión"}</strong>
                                        <span>{resultados[ultimaRevision.resultado]}{ultimaRevision.requiere_revision_manual &&
                                            ultimaRevision.resultado !== "REVISION_MANUAL" && " · Requiere revisión manual"}</span>
                                        <small>{fecha(ultimaRevision.ejecutado_en)}</small>
                                    </div>
                                )}
                            </div>
                            {detalle.pago?.estado === "INCONSISTENTE" && (
                                <div className="pedidos-aviso">
                                    <h5>Qué revisar en Webpay</h5>
                                    <p>Comercio detectó una diferencia en el monto o la referencia del pago.</p>
                                    <ol>
                                        <li>Busca la referencia de este pago en el portal de Webpay correspondiente.</li>
                                        <li>Compara el estado, el monto y la moneda con el total y la referencia guardados en este pedido.</li>
                                        <li>Si la diferencia persiste o no encuentras la transacción, envía el ID del pedido y la referencia al equipo de Comercio.</li>
                                    </ol>
                                    <p>Deja el pedido pendiente de revisión hasta aclarar la diferencia.</p>
                                </div>
                            )}
                            {errorRevision && <p role="alert" className="admin-error">{errorRevision}</p>}
                        </div>
                    </section>
                </section>
            )}

            <div className="pedidos-lista">
                {pagina?.results.map((orden) => (
                    <article className="pedidos-tarjeta" data-atencion={orden.requiere_atencion} key={orden.id}>
                        <header className="pedidos-cabecera">
                            <div>
                                <h3>Pedido</h3>
                                {orden.requiere_atencion && <span className="pedidos-atencion">Requiere atención</span>}
                                <p className="pedidos-id">{orden.id}</p>
                            </div>
                            <div className="pedidos-total">
                                <span>Total</span>
                                <strong>{monto(orden.total, orden.moneda)}</strong>
                            </div>
                        </header>
                        <EstadosPedido orden={orden} />
                        <footer className="pedidos-pie">
                            <span>Creado {fecha(orden.creado_en)}</span>
                            <button type="button" disabled={ocupado} onClick={() => ejecutar(async () => {
                                setDetalle(null);
                                setResultadoActual(null);
                                setErrorRevision("");
                                setDetalle(await solicitar("/" + orden.id));
                            })}>Ver detalle</button>
                        </footer>
                    </article>
                ))}
            </div>

            {pagina?.count > 0 && (
                <nav className="admin-pestanas" aria-label="Páginas de pedidos">
                    <button type="button" disabled={ocupado || !pagina.previous}
                        onClick={() => cambiarPagina(pagina.filtros, pagina.numero - 1)}>Anterior</button>
                    <span>Página {pagina.numero} · {pagina.count} pedidos</span>
                    <button type="button" disabled={ocupado || !pagina.next}
                        onClick={() => cambiarPagina(pagina.filtros, pagina.numero + 1)}>Siguiente</button>
                </nav>
            )}

        </section>
    );
}
