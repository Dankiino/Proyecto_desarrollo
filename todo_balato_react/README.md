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
  productos. Inicio muestra las categorías activas y hasta cuatro productos
  disponibles (`disponible=true`), junto con los textos, el banner y el tema
  activo obtenidos desde Gestión.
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
| Destacados disponibles de Inicio | Catálogo `GET /api/productos?page=1&page_size=4&disponible=true` |
| Detalle de producto activo | Catálogo `GET /api/productos/<producto_id>` |
| Calcular carrito | Comercio `POST /api/carrito/calcular` |
| Combinar carrito al iniciar sesión | Comercio `POST /api/carrito/combinar` |
| Guardar o cambiar cantidad | Comercio `PUT /api/carrito/items/<producto_id>` |
| Quitar producto | Comercio `DELETE /api/carrito/items/<producto_id>` |
| Consultar carrito guardado | Comercio `GET /api/carrito` |
| Crear orden pendiente | Comercio `POST /api/checkout` |
| Iniciar pago en Webpay | Comercio `POST /api/pagos/iniciar` |
| Retorno de Webpay (en Comercio) | Comercio `GET/POST /api/pagos/webpay/retorno` (redirige a `/pago/resultado?orden=<orden_id>`) |
| Consultar estado y resumen de una orden | Comercio `GET /api/ordenes/<orden_id>` (requiere JWT del cliente dueño) |
| Consultar contenidos y tema público | Gestión `GET /api/contenidos` |
| Consultar/editar contenidos (admin) | Gestión `GET/PATCH /api/admin/contenidos` |
| Cambiar tema activo (admin) | Gestión `PUT /api/admin/tema-activo` |
| Solicitar recuperación de contraseña | Gestión `POST /api/recuperar-password` |
| Restablecer contraseña | Gestión `POST /api/restablecer-password` |

El registro envía nombre y apellido por separado. Checkout envía el token JWT y
la cabecera `Idempotency-Key`.

### Flujo de pago con Webpay

```
Cliente → POST /api/checkout         → Comercio crea orden PENDIENTE_PAGO
Cliente → POST /api/pagos/iniciar    → Comercio crea transacción en Webpay y devuelve { url, token_ws }
React   → formulario POST a url con token_ws → Webpay
Webpay  → pagos/webpay/retorno       → Comercio valida/commit con Webpay y guarda estado real
Comercio → redirige a /pago/resultado?orden=<orden_id> → React
React   → GET /api/ordenes/<orden_id> → Muestra estado real guardado por Comercio
```

**URL de retorno configurada por defecto en Comercio (`FRONTEND_RESULT_URL`):**
`http://localhost:5173/pago/resultado` (desarrollo local)

Como el JWT en React vive solo en memoria, al volver desde Webpay la página `/pago/resultado`
permite iniciar sesión ahí mismo para consultar `GET /api/ordenes/<orden_id>` sin asumir nunca
que el pago fue aprobado.

### Estado y resumen de la orden

Después de crear una orden, la pantalla muestra su identificador, fecha, total,
moneda y las líneas con los nombres y precios originales guardados por
Comercio. El botón **Actualizar estado** vuelve a pedir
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

## Página de Inicio (Catálogo y Gestión)

La vista [Home.jsx](src/pages/Home.jsx) conserva el diseño, la navegación y las
tarjetas existentes (`ProductCard`), y consulta dos servicios:

- **Catálogo (`VITE_CATALOGO_API_URL`):**
  - `GET /api/categorias` para mostrar las categorías activas (cada botón navega
    a Catálogo filtrado por esa categoría).
  - `GET /api/productos?page=1&page_size=4&disponible=true` para mostrar hasta
    cuatro productos disponibles (con botones *Ver detalle* y *Agregar al Carrito*).
- **Gestión (`VITE_GESTION_API_URL`):**
  - `GET /api/contenidos` (vía `obtenerContenidosPublicos` en `src/services/contenidos.js`,
    cargado desde `App.jsx`) para obtener los textos administrables de Inicio
    (`titulo`, `eslogan`, `titulo_categorias`, `titulo_destacados`), el banner
    (`banner_principal` con `texto_alternativo` y `banner_enlace`) y los colores
    del tema activo (`color_primario`, `color_secundario`, `color_fondo`,
    `color_texto`, `color_acento`), aplicados con `aplicarTema` (`src/utils/tema.js`).

Cada bloque (contenidos/tema, categorías y productos destacados) maneja de forma
independiente su estado de carga, error con botón **Reintentar** y estado vacío,
sin presentar un fallo o un formato inválido como si fuera una respuesta exitosa.

### Cómo probar Inicio

1. **Con servicios reales:** levanta Gestión (`8000`), Comercio (`8001`) y
   Catálogo (`8002`), configura `.env.local` desde `.env.example` e inicia Vite
   (`npm run dev -- --strictPort`).
2. **Con respuestas de prueba (sin esperar a Gestión/DEA-35 o sin backend):**
   define `VITE_INICIO_MOCK` en `.env.local` o agrega `?mockInicio=<modo>` en la
   URL del navegador (`http://localhost:5173/?mockInicio=exito`). Modos disponibles:
   - `exito` (o `true`): simula Catálogo y Gestión con 4 productos disponibles,
     categorías, banner y tema `balato-crema`.
   - `gestion`: consulta **Catálogo real** y simula solo los contenidos y tema de
     Gestión mientras se termina `DEA-35`.
   - `tema_oscuro` / `tema_clasico`: prueba el cambio de tema dinámico.
   - `vacio`: verifica los mensajes cuando no hay contenidos, categorías ni
     productos disponibles.
   - `error`, `error_catalogo`, `error_gestion`: verifica los mensajes de error y
     el botón **Reintentar** ante caída de uno o ambos servicios.
3. **Comprobaciones recomendadas:**
   - Hacer clic en una categoría y comprobar que abre Catálogo con ese filtro.
   - Hacer clic en el banner, en *Ver detalle* y en *Agregar al Carrito*.
   - Revisar en escritorio y móvil (por ejemplo `360px` y `1280px`) y recorrer
     toda la página usando solo teclado (`Tab`, `Shift+Tab` y `Enter`).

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

## Probar el flujo de pago con Webpay (DEA-49)

### Requisitos previos

- DEA-47 (validación de carrito y creación de órdenes) debe estar desplegado en Comercio.
- DEA-48 (integración Webpay en Comercio) debe estar desplegado y con `FRONTEND_RESULT_URL`
  apuntando a `http://localhost:5173/pago/resultado` (valor por defecto en Comercio).
- Tarjeta de prueba Webpay Plus: `4051 8856 0044 6623`, CVC `123`, vencimiento cualquier
  fecha futura, RUT `11.111.111-1`.

### Pasos del flujo feliz

1. Inicia sesión con una cuenta de cliente (rol `CLIENTE`, estado `ACTIVO`).
2. Agrega productos al carrito y navega a **Carrito de Compras**.
3. Verifica que no haya problemas (productos sin stock o inactivos).
4. Haz clic en **Continuar al Pago ➔** → pantalla de checkout.
5. El resumen muestra el total calculado por Comercio. Si cambió respecto al
   carrito, aparece un aviso y se pide confirmar el nuevo precio.
6. Haz clic en **Pagar con Webpay** → React crea la orden (`POST /api/checkout`),
   inicia el pago (`POST /api/pagos/iniciar`) y envía el formulario POST a Webpay.
7. En Webpay usa la tarjeta de prueba y completa el pago.
8. Webpay vuelve a Comercio y Comercio redirige a `/pago/resultado?orden=<id>`.
9. Inicia sesión si se reinició la memoria y React consulta `GET /api/ordenes/<id>`
   mostrando el estado real guardado por Comercio (`CONFIRMADA` / `RECHAZADA`, etc.).

### Probar errores y casos alternativos

| Escenario | Cómo simularlo |
|---|---|
| **Cancelación en Webpay** | En la pantalla de Webpay, haz clic en "Anular" o "Volver" |
| **Tiempo agotado** | Deja la pantalla de Webpay abierta sin pagar; espera a que Webpay cierre la sesión |
| **Pago rechazado** | Usa la tarjeta de prueba con fondos insuficientes (ver docs Transbank) |
| **Sesión vencida** | Recarga el navegador antes de volver de Webpay; al volver, verás el mensaje de sesión vencida |
| **Error de conexión** | Apaga el servicio Comercio antes de hacer clic en "Pagar"; el botón muestra el error y no vacía el carrito |
| **Doble clic / reintento** | El botón queda deshabilitado (`enviando=true`) durante toda la solicitud; la `Idempotency-Key` evita duplicados en Comercio |
| **Total cambiado** | Modifica el precio de un producto en Comercio entre que el cliente abre el carrito y hace checkout; aparecerá el aviso de precio actualizado |

### Verificar en celular

1. Averigua la IP local del computador (p.ej. `192.168.1.10`).
2. En `.env.local`, configura las variables `VITE_*_API_URL` con esa IP.
3. Abre `http://192.168.1.10:5173` en el celular (misma red WiFi).
4. La URL de retorno en Webpay debe apuntar a `http://192.168.1.10:5173/retorno-webpay`.

### Rutas de la SPA relacionadas con el pago

| Ruta en el navegador | Pantalla |
|---|---|
| `/` → navegar a "pago" | Checkout (resumen + botón Pagar con Webpay) |
| `/pago/resultado?orden=<uuid>` | Retorno desde Comercio tras pasar por Webpay |
| `/pago/resultado` (sin `orden`) | Retorno sin orden identificable |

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

## Navegación, rutas inexistentes y acceso administrativo

- **Página no encontrada (404):** cualquier ruta desconocida en la SPA (distinta de `/`, `/admin`, `/activar`, `/restablecer-password` y `/pago/resultado`) muestra `NotFoundPage.jsx` sin exponer errores internos ni datos sensibles, con acceso directo al inicio y al catálogo.
- **Redirección automática de `ADMIN`:** si un usuario con rol `ADMIN` inicia sesión desde **Cuenta** en la tienda pública, la aplicación lo redirige automáticamente a `/admin` sin ejecutar operaciones de carrito.
- **Reintento de correos fallidos:** el reintento de avisos de compra confirmada que hayan quedado pendientes o fallidos se opera desde Comercio mediante `python manage.py reintentar_notificaciones` (y su visor en el admin de Django de Comercio).
