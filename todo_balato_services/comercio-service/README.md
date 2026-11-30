# Servicio de Comercio

Servicio Django responsable de las operaciones de carrito y checkout. Usa base de datos relacional (`COMERCIO_DATABASE_URL`, con PostgreSQL en `comercio_db` o SQLite local en desarrollo) y consulta los datos de productos a `catalogo-service` vía HTTP (`ordenes/catalogo_client.py`), sin acceso directo a MongoDB (MongoDB pertenece exclusivamente a `catalogo-service`).

## Variables de entorno

Completa `.env` a partir de `.env.example` con los valores correspondientes:

- `COMERCIO_DATABASE_URL`: cadena de conexión de base de datos para Comercio (por ejemplo, PostgreSQL en `comercio_db` o `sqlite:///comercio_db.sqlite3` en desarrollo local).
- `CATALOGO_API_URL`: URL base de la API de `catalogo-service`.
  - Ejemplo: `CATALOGO_API_URL=http://localhost:8002/api`
- `CATALOGO_SERVICIO_TOKEN`: credencial de servicio que debe coincidir exactamente con la configurada en `catalogo-service`. Se envía mediante la cabecera HTTP `X-Service-Token`.
- `JWT_SIGNING_KEY`: debe ser exactamente la misma clave configurada en Gestión.

No incluyas configuraciones ni credenciales de conexión directa a MongoDB en Comercio, no uses valores de ejemplo como credenciales reales y no compartas el archivo `.env`.
## Configuración local

Ubicado en `comercio-service`:

### En macOS / Linux

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### En Windows (CMD)

```cmd
python -m venv venv
venv\Scripts\activate.bat
pip install -r requirements.txt
copy .env.example .env
```

Si usas PowerShell y aparece un error indicando que la ejecución de scripts está bloqueada, permite la activación solo en esa terminal y activa el entorno:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

El cambio de política termina al cerrar esa terminal. En CMD, usa
`venv\Scripts\activate.bat` como en los comandos de configuración.

Completa `.env` con los valores privados del equipo:

- `COMERCIO_DATABASE_URL`: conexión PostgreSQL de Comercio.
- `CATALOGO_API_URL`: URL base de la API de Catálogo (local: `http://127.0.0.1:8002/api`).
- `CATALOGO_SERVICIO_TOKEN`: credencial privada compartida con Catálogo para autorizar las operaciones internas de inventario.
- `JWT_SIGNING_KEY`: debe ser exactamente la misma clave configurada en Gestión.
- `GESTION_URL`: URL base de Gestión (local: `http://127.0.0.1:8000`).
- `WEBPAY_COMMERCE_CODE`, `WEBPAY_API_KEY`: credenciales de sandbox de Webpay Plus (se piden al equipo por canal seguro).
- `WEBPAY_RETURN_URL`: URL de Comercio a la que Webpay devuelve al cliente (local: `http://127.0.0.1:8001/api/pagos/webpay/retorno`).
- `FRONTEND_RESULT_URL`: página de React a la que se redirige al cliente tras el pago.

No uses las credenciales de ejemplo como valores reales ni compartas el archivo
`.env`.

## Migraciones e inicio

```bash
python manage.py migrate
python manage.py runserver 127.0.0.1:8001
```

La API local queda disponible bajo `[http://127.0.0.1:8001/api/](http://127.0.0.1:8001/api/)`.

Para desarrollo local, CORS permite los orígenes de Vite `http://localhost:5173` y `[http://127.0.0.1:5173](http://127.0.0.1:5173)`.

## Integración con Catálogo (HTTP)

- **Endpoint consumido:** `GET {CATALOGO_API_URL}/productos/<producto_id>/` (endpoint de lectura de `catalogo-service`).
- **Formato de datos esperado / normalizado:** el cliente valida la respuesta HTTP y trabaja con los campos mínimos:
  - `identificador`
  - `nombre`
  - `precio`
  - `moneda`
  - `estado`
  - `stock_disponible`
- **Manejo explícito de errores:** ante `404` (producto no encontrado), respuestas JSON/campos inválidos o caída/timeout de `catalogo-service`, se lanzan excepciones explícitas (`ProductoNoEncontradoError`, `RespuestaCatalogoInvalidaError`, `CatalogoNoDisponibleError`) sin convertirlos en productos vacíos ni en falsos éxitos; en `POST /api/carrito/calcular`, los ítems inexistentes se reportan con `problema: "no_existe"` (`puede_pagar: false`) y la falta de disponibilidad de Catálogo responde `503 Service Unavailable`.


### Operaciones internas de inventario (DEA-46)

Comercio se comunica con Catálogo exclusivamente mediante HTTP, utilizando `ordenes/catalogo_client.py` y el adaptador `ordenes/inventario.py`.

Todas las operaciones internas requieren la cabecera `X-Service-Token`, cuyo valor se obtiene de la variable de entorno `CATALOGO_SERVICIO_TOKEN`.

| Método | Ruta relativa a CATALOGO_API_URL | Operación |
|---|---|---|
| POST | `/interno/productos/consulta/` | Consultar precios y disponibilidad |
| POST | `/interno/reservas/` | Reservar todas las líneas de una orden |
| GET | `/interno/reservas/<orden_id>/` | Consultar una reserva |
| POST | `/interno/reservas/<orden_id>/confirmar/` | Descontar stock físico y reservado |
| POST | `/interno/reservas/<orden_id>/liberar/` | Liberar stock reservado |

La creación de una reserva envía el identificador único de la orden y todas sus líneas, incluyendo `producto_id` y `cantidad`.

El cliente HTTP utiliza un timeout de 5 segundos y distingue los siguientes errores:

- `StockInsuficienteError`: stock insuficiente.
- `SolicitudInventarioInvalidaError`: solicitud inválida.
- `PermisoInventarioDenegadoError`: credencial ausente o incorrecta.
- `ProductoNoEncontradoError`: producto inexistente o no disponible.
- `ReservaNoEncontradaError`: reserva inexistente.
- `CatalogoNoDisponibleError`: servicio no disponible o fallo de conexión.
- `RespuestaCatalogoInvalidaError`: respuesta inesperada o inválida.
- `CatalogoError`: otros conflictos de inventario.

Los estados de reserva utilizados son `RESERVADA`, `CONFIRMADA` y `LIBERADA`.

Se verificó la idempotencia secuencial de las operaciones de creación, confirmación y liberación. La seguridad bajo operaciones concurrentes queda pendiente de validación en Catálogo (DEA-42).


### Verificación sin acceso directo a MongoDB

1. Confirma que `comercio-service` no tenga `pymongo` en `requirements.txt` ni conexiones/credenciales de MongoDB en `settings.py`, `.env`, `.env.example` o `importar_mock.py`.
2. Configura `CATALOGO_API_URL` en `.env` (por ejemplo, `http://localhost:8002/api`) y levanta `catalogo-service` (`8002`) y `comercio-service` (`8001`).
3. Prueba `POST /api/carrito/calcular` (y `POST /api/checkout` cuando aplique) en `comercio-service` con un `producto_id` existente, con uno inexistente (`200` con `problema: "no_existe"`) y con `catalogo-service` detenido (`503`) para verificar que la comunicación ocurre por HTTP y los errores se reportan explícitamente sin que Comercio acceda a MongoDB.

## Endpoints implementados

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| POST | `/api/carrito/calcular` | público | Calcula el carrito (anónimo) con productos consultados a Catálogo |
| GET | `/api/carrito` | cliente activo | Consulta el carrito guardado, con precios, stock y avisos recalculados en Catálogo |
| PUT | `/api/carrito/items/<producto_id>` | cliente activo | Fija la cantidad de un producto en el carrito guardado (agrega si no estaba; con `0` lo quita) |
| DELETE | `/api/carrito/items/<producto_id>` | cliente activo | Quita un producto del carrito guardado |
| POST | `/api/carrito/combinar` | cliente activo | Combina el carrito anónimo con el carrito guardado de la cuenta |
| POST | `/api/checkout` | cliente activo | Procesa la solicitud de checkout autenticada |
| GET | `/api/ordenes/<orden_id>` | cliente activo, dueño de la orden | Consulta estados y resumen guardado de una orden |

El checkout requiere un JWT válido emitido por Gestión y la cabecera
`Idempotency-Key`. En cada solicitud autenticada, Comercio consulta a Gestión
(`GET /api/usuarios/me`) el rol y el estado vigentes: una cuenta bloqueada deja
de comprar aunque conserve un token emitido antes del bloqueo. Si Gestión no
responde, la solicitud se rechaza con 503 (no se asume que la cuenta sigue activa).
Solo se permite checkout a `CLIENTE` activo. El carrito debe tener al menos un
producto, cantidades enteras positivas y un solo renglón por producto. El total
se vuelve a calcular consultando Catálogo; si cambió frente a `total_esperado`,
se responde `409 precio_cambiado` con los precios y total vigentes. La misma
clave y el mismo pedido devuelven la orden original; reutilizarla con otro
pedido devuelve `409 conflicto`.

Antes de persistir la orden, checkout llama a `ordenes/inventario.py`
para reservar todas las líneas mediante la API interna de Catálogo.

- Si la reserva falla, no se crea la orden.
- Si no existe stock suficiente, responde `409 stock_insuficiente`.
- Si Catálogo no está disponible, responde `503 inventario_no_disponible`.
- Si el precio cambia durante la reserva, se intenta liberar el stock y se responde `409 precio_cambiado`.
- Si la reserva contiene precios inválidos, se intenta liberar el stock y se responde `502 respuesta_catalogo_invalida`.
- Si la reserva es exitosa, la orden se crea en estado `PENDIENTE_PAGO`, con un vencimiento de reserva de 15 minutos registrado en Comercio.

El vencimiento se gestiona desde Comercio mediante el proceso de conciliación.
Catálogo no libera automáticamente las reservas por tiempo transcurrido.

### Consultar una orden

`GET /api/ordenes/<orden_id>` requiere una sesión de cliente activo. Comercio
filtra por el identificador de orden y el `cliente_id` autenticado; una orden de
otra cuenta y un identificador inexistente devuelven el mismo `404`:
`{"error":{"codigo":"no_encontrada","mensaje":"Orden no encontrada."}}`.

La respuesta contiene el estado de la orden (`estado`), el del pago
(`estado_pago`, `null` si aún no hay pago), el total, moneda, fecha de creación
y las líneas con nombre, precio unitario, cantidad y subtotal guardados al
comprar. No se consulta el catálogo para reconstruir esos valores históricos.
Estados principales de la orden: `PENDIENTE_PAGO`, `CONFIRMACION_PENDIENTE`,
`CONFIRMADA`, `RECHAZADA` y `CANCELADA`; también pueden aparecer
`VENCIDA` o `REVISION_REQUERIDA`. El pago puede estar `PENDIENTE`, `APROBADO`,
`RECHAZADO`, `CANCELADO`, `POR_VERIFICAR` o `INCONSISTENTE`.

No se implementa un historial/listado de órdenes en esta tarea. La consulta es
por identificador y solo devuelve órdenes propias.

## Pago con Webpay Plus (ambiente de prueba)

El cliente siempre usa `IntegrationType.TEST`: no se cobra dinero real. Las credenciales y las URLs
salen solo de variables de entorno (nada en el repositorio ni en React). Comercio nunca pide ni guarda
números de tarjeta: el cliente los ingresa en el formulario de Webpay.

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/api/pagos/iniciar` | Cliente dueño de la orden. Verifica la reserva existente al iniciar una nueva transacción; devuelve `url` y `token_ws` para redirigir a Webpay |
| GET/POST | `/api/pagos/webpay/retorno` | Webpay devuelve aquí al cliente. Comercio verifica con Webpay y redirige a `FRONTEND_RESULT_URL?orden=<id>` (sin token) |
| POST | `/api/pagos/<orden_id>/reverificar` | Cliente dueño. Vuelve a revisar un pago sin resultado o con confirmación pendiente |

Flujo y reglas (módulo `ordenes/pagos.py`):

- La orden se confirma (`CONFIRMADA`) solo si Webpay devuelve `AUTHORIZED` con `response_code` 0, el `buy_order` y el
  monto coinciden con la orden y Catálogo consolidó el stock. Si falta la consolidación queda en `CONFIRMACION_PENDIENTE`.
- Rechazo (`RECHAZADA`) o cancelación con `TBK_TOKEN` (`CANCELADA`): se guarda el estado y se libera el stock.
- Si Webpay autoriza pero el monto o la orden no coinciden: pago `INCONSISTENTE`, orden `REVISION_REQUERIDA`, sin confirmar.
- Retorno repetido: se bloquea el pago (`select_for_update`); un pago ya resuelto no repite el `commit` ni descuenta stock otra vez.
- Si Webpay no responde: pago `POR_VERIFICAR`, la orden no se muestra aprobada; `reverificar` consulta el estado antes de repetir el `commit`.
- `buy_order` es `"O"` + 25 caracteres del id de la orden (Webpay admite máximo 26). El token se guarda en `Pago.token_ws`
  y no se escribe en logs ni en respuestas públicas.
- Webpay Plus no devuelve moneda: solo se crean transacciones de órdenes en CLP.
- DEA-46: `ordenes/inventario.py` implementa las operaciones de reserva,
  verificación, consolidación y liberación mediante la API HTTP de Catálogo.
- El inicio de pago rechaza las reservas vencidas con `409 reserva_vencida`.
- Antes de crear una nueva transacción Webpay, se verifica que la reserva
  esté activa y coincida con las líneas de la orden. Si la verificación falla,
  responde `503 reserva_no_disponible`.
- Queda pendiente la validación de concurrencia sobre una misma reserva en Catálogo.

### Pruebas

Para ejecutar las pruebas en PowerShell utilizando una base de datos
SQLite temporal, sin afectar PostgreSQL compartido:

```powershell
$env:COMERCIO_DATABASE_URL = "sqlite:///:memory:"
python manage.py test ordenes
Remove-Item Env:COMERCIO_DATABASE_URL
```

`ordenes/test_pagos.py` simula Webpay y el inventario: aprobación, rechazo, cancelación, respuesta alterada (monto y
orden), retorno repetido, Webpay sin respuesta con nueva revisión, doble clic, orden ajena y administrador.
`ordenes/tests.py` cubre entradas inválidas y duplicadas, permisos, reintentos y
conflictos de idempotencia, precio actualizado, snapshot de líneas, falta de
stock, Catálogo no disponible y reserva simulada antes de persistir la orden.


### Resultados de pruebas DEA-46 (29-11-2026)

| Módulo | Pruebas aprobadas |
|---|---:|
| Cliente HTTP e inventario | 23/23 |
| Checkout | 16/16 |
| Pagos | 17/17 |
| Conciliación | 5/5 |
| Total | 61/61 |

Las pruebas automatizadas se ejecutaron con SQLite en memoria.

También se realizaron pruebas de integración HTTP contra Catálogo,
utilizando una base de datos temporal y aislada en MongoDB Atlas:

- Consulta de productos y disponibilidad.
- Creación y consulta de reservas.
- Confirmación y liberación de stock.
- Idempotencia secuencial de creación, confirmación y liberación.
- Rechazo por stock insuficiente.
- Rechazo de cantidades inválidas.
- Rechazo de credenciales incorrectas.
- Consulta de reservas inexistentes.
- Manejo de servicio no disponible.

Se verificó que Comercio puede funcionar en un entorno virtual
sin PyMongo ni credenciales de MongoDB.

Estas pruebas no incluyeron operaciones concurrentes sobre una misma reserva.
La compra integral con Webpay e inventario real se documenta en la sección
"Compra integral con Catálogo real".

### Pruebas manuales en sandbox (22-11-2026)

Credenciales de integración de Webpay Plus y tarjeta VISA de prueba. En esta ronda el inventario
estaba simulado (`inventario.py` con `return`); la compra con Catálogo real está más abajo.

| Caso | Resultado observado (orden / pago) |
|---|---|
| Aprobación | `CONFIRMADA` / `APROBADO` |
| Rechazo | `RECHAZADA` / `RECHAZADO` |
| Cancelación ("Anular compra") | `CANCELADA` / `CANCELADO` |
| Respuesta alterada (total modificado antes de pagar) | `REVISION_REQUERIDA` / `INCONSISTENTE` |
| Retorno repetido | Nada cambia |
| Webpay sin respuesta (API key falsa) | `PENDIENTE_PAGO` / `POR_VERIFICAR`, nunca aprobada. Webpay abortó la transacción antes del reintento (422 `aborted`) |

El caso "Webpay sin respuesta" se cubre además con pruebas automáticas (`test_pagos.py`).

## Conciliación y recuperación de órdenes (DEA-49)

### Compra integral con Catálogo real (29-11-2026)

Producto `prod_0001`, cantidad 1. Stock inicial: físico 70, reservado 4 (había 4 reservas previas).

| Caso | Orden / pago | Stock físico | Stock reservado |
|---|---|---|---|
| Orden creada, sin pagar | `PENDIENTE_PAGO` / `PENDIENTE` | 70 | 5 |
| Aprobación | `CONFIRMADA` / `APROBADO` | 69 | 4 |
| Retorno repetido (3 veces) | sin cambios | 69 | 4 |
| Rechazo | `RECHAZADA` / `RECHAZADO` | sin cambio | vuelve al valor previo |
| Cancelación | `CANCELADA` / `CANCELADO` | sin cambio | vuelve al valor previo |

### Cuándo se ejecuta
- De forma periódica/programada (por ejemplo, cada 5–15 minutos mediante cron o tarea programada) o de forma manual/operativa cuando existan órdenes con `reserva_expira_en` vencido, pagos pendientes o incidentes de disponibilidad de Webpay o Catálogo.
- Antes de liberar stock por vencimiento, el proceso consulta el estado en Webpay (`ordenes/conciliacion.py`): si el pago fue aprobado tarde, intenta consolidar el stock; si no hubo pago aprobado, marca la orden como `VENCIDA` y libera el stock reservado.
- Si el pago fue aprobado pero Catálogo no puede descontar/consolidar el stock, deja la orden en `REVISION_REQUERIDA` (sin marcarla como compra completada) y registra `requiere_revision_manual=True` en `EjecucionConciliacion`.

### Cómo repetir la ejecución de forma segura
El comando de gestión `conciliar_ordenes` es idempotente (puede repetirse cuantas veces sea necesario sin cobrar dos veces ni modificar el stock más de una vez) y registra fecha, resultado, número de intentos y error saneado (sin tokens, contraseñas ni credenciales):

```bash
python manage.py conciliar_ordenes
```

Opcionalmente, para procesar un lote limitado:

```bash
python manage.py conciliar_ordenes --limite 50
```

Para ejecutar las pruebas de conciliación:

```bash
python manage.py test ordenes.test_conciliacion
```


## Correos de confirmación de compra

Cuando una compra pasa a `CONFIRMADA` (pago `APROBADO` verificado por Comercio
contra Webpay y stock consolidado en Catálogo, ya sea en el retorno directo o en
conciliación tardía), `ordenes/notificaciones.py` registra y envía dos avisos:

- `CONFIRMACION_CLIENTE`: al correo almacenado en `Orden.cliente_correo`.
- `CONFIRMACION_ADMIN`: al correo configurado en `ADMIN_NOTIFICATION_EMAIL`.

Nunca se envían correos por un retorno del navegador sin verificar, ni en pagos
rechazados, cancelados, inconsistentes o pendientes de consolidación.

### Configuración por variables de entorno

Por defecto Django imprime los correos en la consola del servidor
(`django.core.mail.backends.console.EmailBackend`). Para envío SMTP real, define
en tu `.env` local (nunca en el repositorio):

```env
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_TIMEOUT=10
EMAIL_HOST_USER=usuario-smtp
EMAIL_HOST_PASSWORD=clave-smtp
DEFAULT_FROM_EMAIL=Todo Balato <no-reply@todobalato.cl>
ADMIN_NOTIFICATION_EMAIL=admin@todobalato.cl
NOTIFICACION_MAX_INTENTOS=3
```

### Idempotencia, reintentos y seguridad

- `ordenes_notificacion` tiene restricción única por `(orden, tipo)` y bloqueo
  `select_for_update`, impidiendo avisos duplicados ante eventos o retornos
  repetidos.
- Cada aviso registra destinatario, tipo, estado (`PENDIENTE`, `ENVIADO`,
  `FALLIDO`), número de intentos, fecha de envío (`enviado_en`) y último error.
- Si el proveedor de correo falla, la orden permanece `CONFIRMADA` y el aviso
  queda `PENDIENTE` para reintento hasta alcanzar `NOTIFICACION_MAX_INTENTOS`,
  momento en que pasa a `FALLIDO` para revisión en el admin de Django.
- Ni el correo ni `ultimo_error` ni los logs contienen contraseñas, datos de
  tarjeta ni `token_ws` (cualquier secreto en excepciones se redacta).

Para reintentar avisos pendientes (o recuperar fallidos con `--incluir-fallidas`):

```cmd
python manage.py reintentar_notificaciones
python manage.py reintentar_notificaciones --incluir-fallidas
```

### Prueba local

1. Con `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend`, ejecuta
   las pruebas automatizadas (envío, proveedor fuera de línea, reintento,
   agotamiento de intentos, conciliación tardía, privacidad y evento repetido):
   ```cmd
   python manage.py test ordenes.test_notificaciones
   ```
2. Para ver los correos impresos en consola en local, confirma una orden de
   prueba o ejecuta desde `python manage.py shell`:
   ```python
   from ordenes.notificaciones import enviar_confirmacion_compra
   enviar_confirmacion_compra("<uuid-de-orden-confirmada>")
   ```

## Revisión administrativa de pedidos

Los tres endpoints requieren un JWT de Gesti?n y verifican el rol `ADMIN` y
estado `ACTIVO` contra el perfil vigente. Aplicar la migración de Comercio
`0005_revisionadministrativa` antes de habilitar el panel.

- `GET /api/admin/ordenes` devuelve 20 pedidos por página y admite `page`,
  `estado`, `desde`, `hasta` y `solo_atencion`. Las fechas ISO `YYYY-MM-DD`
  se aplican de forma inclusiva a la fecha de creación en UTC. Los pedidos
  con confirmación pendiente, revisión requerida, o pago por verificar o
  inconsistente se marcan como casos que requieren atención.
- `GET /api/admin/ordenes/{id}` devuelve el detalle guardado, incluido el ID
  del cliente, productos, fechas, estado del pago y Última revisión.
- `POST /api/admin/ordenes/{id}/revision` ejecuta las reglas de conciliación.
  Puede consultar Webpay y actualizar el pedido o la reserva según su
  resultado. Cada solicitud deja un registro con administrador, fecha y
  resultado. Los pedidos ya confirmados registran `SIN_CAMBIOS`. Las respuestas
  usan campos permitidos y excluyen tokens, credenciales y errores internos.
