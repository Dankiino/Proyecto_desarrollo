# React conectado a Django: versión sencilla

Esta copia de trabajo mantiene intacta la aplicación original `todo-balato` y la
copia anterior `todo-balato-integracion`.

## Alcance

- Registro e inicio/cierre de sesión usan los endpoints existentes de Gestión.
- React mantiene el token solo en memoria; al recargar la página se inicia una
  sesión nueva.
- El carrito de quien no ha iniciado sesión (carrito anónimo) se guarda en el
  navegador y sobrevive a recargar la página. Con sesión iniciada, el carrito
  se guarda en Comercio. En ambos casos Comercio calcula precio y disponibilidad.
- Comercio recibe el pedido autenticado y lo crea como pendiente de pago. Esta
  versión no procesa pagos ni pide datos de tarjeta.
- Inicio, catálogo y detalle consultan el servicio público de Catálogo; React no
  se conecta directamente a MongoDB ni usa el fixture local como fuente de
  productos.
- La disponibilidad se muestra en las tarjetas y los productos agotados no se
  pueden agregar al carrito. Comercio vuelve a validar precio y stock.

## Enfoque inspirado en los tutoriales

Los tutoriales muestran la ruta, la vista, el modelo y el formulario de Django;
no enseñan a conectar React ni DRF. Como esta interfaz es React, el formulario
manda datos JSON a las vistas REST que ya existen. El puente es
`src/services/django.js`, con llamadas `fetch` pequeñas y explícitas. No se
agregan librerías HTTP, contextos globales, renovación automática de tokens ni
una arquitectura extra.

Revisa el flujo en `src/pages/AuthPage.jsx` y `src/services/django.js`; las rutas
del servidor están en `usuarios/urls.py` de Gestión y `ordenes/urls.py` de
Comercio. Django devuelve JSON porque el cliente de esta aplicación es React,
no una plantilla Django.

## Rutas usadas

| Acción | Ruta |
|---|---|
| Registrar | Gestión `POST /api/registro` |
| Login | Gestión `POST /api/login` |
| Consultar usuario | Gestión `GET /api/usuarios/me` |
| Logout | Gestión `POST /api/logout` |
| Listar categorías activas | Catálogo `GET /api/categorias` |
| Listar productos activos | Catálogo `GET /api/productos?page=1&page_size=20` |
| Detalle de producto activo | Catálogo `GET /api/productos/<producto_id>` |
| Calcular carrito | Comercio `POST /api/carrito/calcular` |
| Combinar carrito al iniciar sesión | Comercio `POST /api/carrito/combinar` |
| Guardar o cambiar cantidad | Comercio `PUT /api/carrito/items/<producto_id>` |
| Quitar producto | Comercio `DELETE /api/carrito/items/<producto_id>` |
| Consultar carrito guardado | Comercio `GET /api/carrito` (disponible en la API; la pantalla del carrito usa el cálculo de precios y existencias) |
| Crear orden pendiente | Comercio `POST /api/checkout` |
| Consultar estado y resumen de una orden | Comercio `GET /api/ordenes/<orden_id>` (requiere JWT del cliente dueño) |
| Consultar contenidos y tema público | Gestión `GET /api/contenidos` |
| Consultar/editar contenidos (admin) | Gestión `GET/PATCH /api/admin/contenidos` |
| Cambiar tema activo (admin) | Gestión `PUT /api/admin/tema-activo` |
| Solicitar recuperación de contraseña | Gestión `POST /api/recuperar-password` |
| Restablecer contraseña | Gestión `POST /api/restablecer-password` |

El registro envía nombre y apellido por separado. Checkout envía el token JWT y
la cabecera `Idempotency-Key`.

### Estado y resumen de la orden

Después de crear una orden, la pantalla muestra su identificador, fecha, total,
moneda y las líneas con los nombres y precios originales guardados por
Comercio. El botón **Consultar estado en Comercio** vuelve a pedir
`GET /api/ordenes/<orden_id>` con el JWT de la sesión y actualiza el resumen.
El estado de la orden y el del pago se muestran por separado.

Una orden `PENDIENTE_PAGO` se explica como pendiente, nunca como compra
completada. Solo se muestra **Compra confirmada** cuando Comercio devuelve
`CONFIRMADA` y el pago aparece `APROBADO`. Los estados de confirmación pendiente,
rechazo, cancelación, vencimiento y revisión tienen mensajes que aclaran que no
deben confundirse con una compra completada.

La API devuelve el mismo `404 Orden no encontrada` para una orden inexistente
y para una orden que pertenece a otra cuenta. Esta interfaz consulta la orden
actual; no implementa historial paginado.

## Recuperación y restablecimiento de contraseña

- En la pantalla de inicio de sesión, selecciona **¿Olvidaste tu contraseña?**,
  ingresa el correo y React envía `POST /api/recuperar-password` con
  `{ "correo": "..." }`. Gestión devuelve el mismo mensaje tanto para correos
  registrados como no registrados; la interfaz muestra ese mensaje genérico.
- El enlace recibido abre `/restablecer-password?token=...`. La pantalla solicita
  y confirma la nueva contraseña antes de enviar
  `POST /api/restablecer-password` con `{ "token": "...", "password": "..." }`.
  Si no coinciden, no se hace la solicitud. Los errores de contraseña y de
  enlace se muestran para corregirlos; si el enlace falta, venció o ya se usó,
  se puede solicitar otro desde esa misma pantalla.
- Tras un cambio correcto, se quita el token de la barra de direcciones y se
  ofrece volver directamente a **Iniciar sesión**.

### Pasos de prueba

1. En **¿Olvidaste tu contraseña?**, probar un correo registrado y otro que no
   exista. Ambos deben mostrar el mismo texto genérico; solo el registrado
   recibirá el correo.
2. Abrir el enlace de correo y enviar contraseñas distintas: debe mostrarse un
   error y no enviarse la solicitud de restablecimiento.
3. Enviar una contraseña débil: Gestión debe devolver el error de validación y
   el formulario debe permitir reintentar con el mismo enlace.
4. Enviar una contraseña válida: debe mostrarse la confirmación, desaparecer el
   token de la URL y estar disponible el acceso a iniciar sesión.
5. Reutilizar el enlace o probar uno vencido/alterado, y también abrir
   `/restablecer-password` sin `token`: debe mostrarse el error y habilitarse
   la solicitud de un enlace nuevo.
6. Desde `todo_balato_react`, ejecutar `npm run lint` y `npm run build`.

## Carrito guardado y carrito anónimo

**Sin sesión (carrito anónimo).** El carrito se guarda en el navegador, en
`localStorage`, bajo la clave `todo_balato_carrito_anonimo`. Solo contiene el
identificador de cada producto y su cantidad (por ejemplo
`[{"id":"prod_0001","cantidad":2}]`); precios y stock se consultan siempre a
Comercio. Si el navegador bloquea el almacenamiento, el carrito sigue
funcionando en memoria, pero se pierde al recargar.

**Al iniciar sesión.** React envía el carrito anónimo a Comercio
(`POST /api/carrito/combinar`) y el resultado pasa a ser el carrito de la
pantalla. Después borra el carrito anónimo del navegador, para que no vuelva a
mezclarse en otro inicio de sesión. Si la combinación falla (por ejemplo,
Comercio apagado), el inicio de sesión muestra el error y el carrito anónimo no
se pierde.

**Regla de combinación.** Si un producto está en ambos carritos, queda la
**mayor** cantidad (no se suman). Con 2 unidades en el carrito anónimo y 3 en la
cuenta, quedan 3. Un producto que está en un solo carrito se agrega tal cual.
Combinar varias veces da siempre el mismo resultado, así que no se crean líneas
duplicadas. La regla completa está en el README de Comercio.

**Con sesión iniciada.** Agregar, cambiar cantidad y quitar productos se guarda
en Comercio (`PUT` y `DELETE` sobre `/api/carrito/items/<producto_id>`). El
carrito de una cuenta nunca se guarda en el navegador. Al cerrar sesión se vacía
el carrito de la pantalla, para que la siguiente persona que use el computador
no lo vea.

**Recuperar el carrito.** Como el token se mantiene solo en memoria, al recargar
la página con sesión iniciada hay que volver a iniciar sesión; al hacerlo, el
carrito de la cuenta se recupera desde Comercio. Si no había sesión, el carrito
anónimo se recupera del navegador. Al confirmar un pedido, el carrito guardado
en Comercio se vacía.

**Avisos.** La pantalla del carrito indica, en cada producto, si ya no existe,
está inactivo, está agotado o no tiene stock suficiente para la cantidad
elegida, y mantiene bloqueado el botón de pago hasta corregirlo.

### Contrato público del catálogo

Las rutas de Catálogo son públicas y no requieren una cuenta. El listado acepta
`page` (desde 1) y `page_size` (por defecto 20, máximo 50), además de `categoria`,
`precio_min`, `precio_max`, `disponible=true` y `orden`. Un tamaño fuera del
rango responde `400`.

El listado responde con `count`, `page`, `page_size` y `results`. Cada producto
incluye `id`, `nombre`, `imagen_principal` (objeto o `null`), `precio`, `moneda`,
`disponible` y `categorias`. El detalle agrega `descripcion`, `imagenes`
(incluido `texto_alternativo`), `stock_disponible` y `actualizado_en`.
Un producto inactivo o inexistente responde `404`.

Inicio y catálogo muestran carga, errores con opción de reintento y mensajes
cuando no hay resultados. Las tarjetas muestran “Agotado” y deshabilitan la
acción de agregar cuando `disponible` es `false`.

## Ejecutar en Windows

Inicia Catálogo en `127.0.0.1:8002`, Gestión en `127.0.0.1:8000` y Comercio
en `127.0.0.1:8001`, cada uno con su `.env` local. Para cambiar la dirección
del catálogo, configura `VITE_CATALOGO_API_URL` en el entorno de Vite (por
ejemplo, `http://127.0.0.1:8002/api`). Luego, desde CMD en esta carpeta:

```cmd
copy .env.example .env.local
npm ci
npm run dev -- --strictPort
```

## Administración de contenidos y temas (DEA-35)

- **Ruta de administración:** `/admin` (por ejemplo `http://127.0.0.1:5173/admin`),
  separada de la navegación pública.
- **Acceso:** inicia sesión con el correo y contraseña de una cuenta con rol
  `ADMIN` y estado `ACTIVO` (creada con `python manage.py createsuperuser` en
  Gestión).
- **Campos editables:**
  - **Inicio:** título principal, eslogan, título de categorías, título de
    destacados, banner principal (URL/ruta y texto alternativo) y enlace del banner.
  - **Contacto:** título, introducción, correo, teléfono y horario.
  - **Quiénes somos:** título, texto principal e imagen (URL/ruta y texto alternativo).
- **Selección de tema:** permite elegir entre los 4 temas aprobados
  (`balato-clasico`, `balato-crema`, `balato-oscuro`, `balato-contraste`). Las
  páginas públicas leen el tema desde Gestión al cargar y aplican sus colores
  mediante variables CSS (`--tema-*` y `data-tema`).
- **Errores y persistencia:** los errores de validación de Django se muestran
  debajo de cada campo sin sobrescribir los valores válidos guardados. Para
  comprobar persistencia, guarda un cambio, reinicia Gestión y recarga la página
  pública.

## Pedidos y pagos en el panel administrativo

En el panel, abre **Pedidos** con una cuenta `ADMIN` y `ACTIVO`. La pestaña parte
mostrando los pedidos que requieren atención. Usa **Alcance** para ver todos,
y filtra por estado o fecha de creación (límites inclusivos, en UTC).
**Ver detalle** muestra los datos guardados en Comercio, incluido el ID del cliente.
**Comprobar pago y pedido** ejecuta la conciliación en Comercio y muestra el resultado por separado. Si el pago ya fue aprobado, el botón indica que comprueba la confirmación del pedido.
El panel usa `VITE_COMERCIO_API_URL`.
