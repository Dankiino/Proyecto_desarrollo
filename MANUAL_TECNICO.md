# Manual Técnico y de Usuario — Todo Balato E-commerce

> [!NOTE]
> Este documento consolida la arquitectura, requisitos, dependencias, configuración de entorno, bases de datos y manuales de usuario del sistema **Todo Balato**, compuesto por un frontend en React y tres microservicios independientes en Django.

---

## Índice

- [1. Visión general de la arquitectura](#1-visión-general-de-la-arquitectura)
  - [Reglas de comunicación entre servicios](#reglas-de-comunicación-entre-servicios)
- [2. Requisitos previos](#2-requisitos-previos)
  - [2.1 Hardware recomendado (desarrollo y pruebas)](#21-hardware-recomendado-desarrollo-y-pruebas)
  - [2.2 Sistema operativo](#22-sistema-operativo)
  - [2.3 Software base necesario](#23-software-base-necesario)
- [3. Librerías, dependencias y software utilizados](#3-librerías-dependencias-y-software-utilizados)
  - [3.1 Frontend (`todo_balato_react/package.json`)](#31-frontend-todo_balato_reactpackagejson)
  - [3.2 Servicio de Gestión (`todo_balato_services/gestion-service/requirements.txt`)](#32-servicio-de-gestión-todo_balato_servicesgestion-servicerequirementstxt)
  - [3.3 Servicio de Comercio (`todo_balato_services/comercio-service/requirements.txt`)](#33-servicio-de-comercio-todo_balato_servicescomercio-servicerequirementstxt)
  - [3.4 Servicio de Catálogo (`todo_balato_services/catalogo-service/requirements.txt`)](#34-servicio-de-catálogo-todo_balato_servicescatalogo-servicerequirementstxt)
- [4. Detalle y explicación de cada módulo del sistema](#4-detalle-y-explicación-de-cada-módulo-del-sistema)
  - [4.1 Servicio de Gestión (`gestion-service`)](#41-servicio-de-gestión-gestion-service)
  - [4.2 Servicio de Comercio (`comercio-service`)](#42-servicio-de-comercio-comercio-service)
  - [4.3 Servicio de Catálogo (`catalogo-service`)](#43-servicio-de-catálogo-catalogo-service)
  - [4.4 Frontend Web (`todo_balato_react`)](#44-frontend-web-todo_balato_react)
- [5. Configuración del entorno](#5-configuración-del-entorno)
  - [5.1 Procedimiento para establecer credenciales y variables](#51-procedimiento-para-establecer-credenciales-y-variables)
  - [5.2 Variables de entorno por componente](#52-variables-de-entorno-por-componente)
- [6. Configuración de la base de datos](#6-configuración-de-la-base-de-datos)
  - [6.1 PostgreSQL (`gestion_db` y `comercio_db`)](#61-postgresql-gestion_db-y-comercio_db)
  - [6.2 MongoDB (`catalogo_db`)](#62-mongodb-catalogo_db)
  - [6.3 Puesta en marcha completa en local](#63-puesta-en-marcha-completa-en-local)
- [7. Manuales de usuario](#7-manuales-de-usuario)
  - [7.1 Tienda Pública (Visitantes y Clientes)](#71-tienda-pública-visitantes-y-clientes)
  - [7.2 Gestión de Cuenta de Cliente](#72-gestión-de-cuenta-de-cliente)
  - [7.3 Carrito, Checkout y Pago con Webpay Plus](#73-carrito-checkout-y-pago-con-webpay-plus)
  - [7.4 Panel Administrativo (`/admin`)](#74-panel-administrativo-admin)

---

## 1. Visión general de la arquitectura

El sistema está organizado bajo una arquitectura de microservicios desacoplados con bases de datos independientes:

| Componente | Carpeta | Puerto local | Base de datos | Responsabilidad principal |
|---|---|---:|---|---|
| **Frontend Web** | `todo_balato_react/` | `5173` | `localStorage` (solo carrito anónimo) | Interfaz de tienda pública, flujo de compra y panel administrativo (`/admin`) |
| **Servicio de Gestión** | `todo_balato_services/gestion-service/` | `8000` | PostgreSQL (`gestion_db`) | Usuarios, autenticación JWT, activación/recuperación, contenidos, temas y contacto |
| **Servicio de Comercio** | `todo_balato_services/comercio-service/` | `8001` | PostgreSQL (`comercio_db`) | Carrito persistente, checkout, órdenes, pagos Webpay Plus, conciliación y correos |
| **Servicio de Catálogo** | `todo_balato_services/catalogo-service/` | `8002` | MongoDB (`catalogo_db`) | Productos, categorías, inventario físico/reservado, ajustes y reservas |

### Reglas de comunicación entre servicios
- **Catálogo (`8002`)** es el único servicio con acceso a MongoDB (`catalogo_db`). Tanto React como Comercio consumen sus datos exclusivamente vía HTTP.
- **Comercio (`8001`)** valida cada solicitud autenticada consultando `GET /api/usuarios/me` en **Gestión (`8000`)** para verificar en tiempo real que la cuenta siga `ACTIVO` y con el rol correspondiente.
- **Comercio (`8001`)** gestiona reservas, confirmaciones y liberaciones de stock en **Catálogo (`8002`)** mediante endpoints internos autenticados con la cabecera `X-Service-Token`.

---

## 2. Requisitos previos

### 2.1 Hardware recomendado (desarrollo y pruebas)
- **Procesador:** 2 núcleos o superior (x64 / ARM64).
- **Memoria RAM:** 4 GB mínimo (8 GB recomendados para ejecutar los 3 servicios Django + Vite + navegador simultáneamente).
- **Almacenamiento:** Al menos 2 GB de espacio libre para entornos virtuales Python (`venv`), dependencias de Node (`node_modules`) y archivos del proyecto.
- **Red:** Conexión a Internet para acceder a PostgreSQL (si se usa Neon), MongoDB Atlas, sandbox de Transbank Webpay Plus y servidor SMTP (si se habilita envío real de correos).

### 2.2 Sistema operativo
- **Windows 10 / 11** (soporte completo documentado con PowerShell y CMD).
- **Linux** o **macOS** (compatibles con Python, Node.js y entornos virtuales `venv`).

### 2.3 Software base necesario
- **Python:** versión `3.12` o superior (entorno de desarrollo verificado con Python `3.14.7` y `3.13`). Incluye `pip` y módulo `venv`.
- **Node.js y npm:** Node.js `v20+` recomendado (verificado con Node `v26.13.1` y npm `11.20.0`).
- **PostgreSQL:** versión `15` o superior (local o instancia administrada como Neon). Cliente `psql` opcional para administración por consola.
- **MongoDB:** clúster en MongoDB Atlas o instancia local MongoDB `8.0` (solo requerido por `catalogo-service`). Cliente `mongosh` opcional.
- **Git:** para control de versiones y clonación del repositorio.

---

## 3. Librerías, dependencias y software utilizados

### 3.1 Frontend (`todo_balato_react/package.json`)

| Paquete | Tipo | Versión | Uso en el sistema |
|---|---|---:|---|
| `react` | Producción | `^19.3.1` | Librería principal de interfaz de usuario |
| `react-dom` | Producción | `^19.3.1` | Renderizado en el DOM |
| `vite` | Desarrollo | `^8.3.4` | Servidor de desarrollo y empaquetador |
| `@vitejs/plugin-react` | Desarrollo | `^6.1.2` | Soporte de React / Fast Refresh en Vite |
| `eslint` | Desarrollo | `^10.13.0` | Análisis estático de código |
| `@eslint/js` | Desarrollo | `^10.0.1` | Reglas base de ESLint |
| `eslint-plugin-react-hooks` | Desarrollo | `^7.1.1` | Validación de reglas de React Hooks |
| `eslint-plugin-react-refresh` | Desarrollo | `^0.5.7` | Validación para recarga rápida de componentes |
| `@types/react` | Desarrollo | `^19.3.0` | Definiciones de tipos para React |
| `@types/react-dom` | Desarrollo | `^19.3.0` | Definiciones de tipos para ReactDOM |
| `globals` | Desarrollo | `^17.13.0` | Variables globales estándar para ESLint |

### 3.2 Servicio de Gestión (`todo_balato_services/gestion-service/requirements.txt`)

| Paquete | Versión | Uso en el servicio |
|---|---:|---|
| `Django` | `6.1.2` | Framework web principal y ORM |
| `djangorestframework` | `3.18.3` | Construcción de endpoints REST y serializers |
| `django-cors-headers` | `4.9.0` | Habilitación de CORS para el frontend |
| `djangorestframework-simplejwt` | `5.5.1` | Emisión, rotación y lista negra (blacklist) de tokens JWT |
| `dj-database-url` | `3.1.2` | Parseo de la URL de conexión PostgreSQL |
| `psycopg2-binary` | `2.9.13` | Driver de conexión a PostgreSQL |
| `python-dotenv` | `1.2.4` | Carga de variables de entorno desde `.env` |

### 3.3 Servicio de Comercio (`todo_balato_services/comercio-service/requirements.txt`)

| Paquete | Versión | Uso en el servicio |
|---|---:|---|
| `Django` | `6.1.2` | Framework web principal y ORM |
| `djangorestframework` | `3.18.3` | Endpoints REST para carrito, checkout, órdenes y pagos |
| `django-cors-headers` | `4.9.0` | Habilitación de CORS (incluye cabecera `idempotency-key`) |
| `djangorestframework-simplejwt` | `5.5.1` | Validación de firma JWT compartida con Gestión |
| `dj-database-url` | `3.1.2` | Parseo de cadena de conexión PostgreSQL o SQLite |
| `psycopg2-binary` | `2.9.13` | Driver de conexión a PostgreSQL |
| `python-dotenv` | `1.2.4` | Carga de variables de entorno desde `.env` |
| `requests` | `2.34.2` | Cliente HTTP para comunicación con Gestión y Catálogo |
| `transbank-sdk` | `6.1.0` | Integración con Webpay Plus (ambiente de pruebas `IntegrationType.TEST`) |

### 3.4 Servicio de Catálogo (`todo_balato_services/catalogo-service/requirements.txt`)

| Paquete | Versión | Uso en el servicio |
|---|---:|---|
| `Django` | `6.1.2` | Framework web (sin ORM relacional; `DATABASES = {}`) |
| `djangorestframework` | `3.18.3` | Endpoints públicos, administrativos e internos |
| `django-cors-headers` | `4.9.0` | Habilitación de CORS para el frontend |
| `python-dotenv` | `1.2.4` | Carga de variables de entorno desde `.env` |
| `pymongo` | `4.19.0` | Cliente oficial para operaciones sobre MongoDB (`catalogo_db`) |

---

## 4. Detalle y explicación de cada módulo del sistema

### 4.1 Servicio de Gestión (`gestion-service`)
Proyecto Django (`gestion/`) con tres aplicaciones principales:

1. **Módulo `usuarios`**
   - **Modelo `Usuario`:** Extiende autenticación por `correo` (único), `nombre`, `apellido`, `rol` (`CLIENTE` o `ADMIN`), `estado` (`PENDIENTE`, `ACTIVO`, `BLOQUEADO`), `creado_en` y `actualizado_en`. Las contraseñas se almacenan únicamente con el hash de Django (`AUTH_PASSWORD_VALIDATORS`).
   - **Modelo `TokenCuenta`:** Almacena el hash SHA-256 de tokens de un solo uso (`ACTIVACION` con vigencia de 24 horas y `RECUPERACION` con vigencia de 1 hora).
   - **Autenticación (`authentication.py`):** `JWTActivoAuthentication` valida el JWT y consulta el estado real de la cuenta en base de datos en cada solicitud, revocando inmediatamente el acceso si el usuario fue bloqueado.
   - **Endpoints públicos:** `/api/registro`, `/api/activar`, `/api/activar/reenviar`, `/api/recuperar-password`, `/api/restablecer-password`, `/api/login`, `/api/logout` (blacklist del refresh token).
   - **Endpoints autenticados / admin:** `/api/usuarios/me`, CRUD `/api/usuarios` y `/api/usuarios/<uuid>`, `/api/usuarios/importar-csv` (máximo 5 MB y 1000 filas UTF-8), `/api/usuarios/:id/bloquear` y `/api/usuarios/:id/desbloquear` (impide autobloqueo y bloqueo/degradación del último `ADMIN` activo).
   - **Límites de tasa (throttling):** `reenvio_activacion` y `recuperacion` limitados a `5/hour` por IP.

2. **Módulo `contenidos`**
   - **Modelos:** `Tema` (paletas visuales aprobadas: `balato-clasico`, `balato-crema`, `balato-oscuro`, `balato-contraste`) y `ContenidoPagina` (clave-valor por página `inicio`, `contacto`, `quienes-somos` con tipo `texto`, `imagen` o `enlace`).
   - **Endpoints:** `GET /api/contenidos` (público), `GET /api/admin/contenidos`, `PATCH /api/admin/contenidos` (actualización atómica) y `PUT /api/admin/tema-activo` (solo `ADMIN` activo).
   - **Comando de carga:** `python manage.py cargar_datos_iniciales` (idempotente, no sobrescribe cambios existentes).

3. **Módulo `contacto`**
   - **Modelo `MensajeContacto`:** Almacena `id`, `nombre` (2–100 caracteres), `correo`, `mensaje` (10–2000 caracteres) y `fecha_recepcion`.
   - **Endpoints:** `POST /api/contacto/` (público), `GET /api/admin/contacto/` y `GET /api/admin/contacto/<id>/` (solo `ADMIN` activo mediante permiso `EsAdminContacto`).

### 4.2 Servicio de Comercio (`comercio-service`)
Proyecto Django (`comercio/`) con la aplicación `ordenes/`:

1. **Autenticación remota (`authentication.py`):** `JWTRemotoAuthentication` verifica la firma del JWT con `JWT_SIGNING_KEY` y consulta a Gestión (`GET /api/usuarios/me`) para validar estado `ACTIVO` y rol vigente. Si Gestión no responde, retorna `503`.
2. **Carrito y cotización:**
   - `POST /api/carrito/calcular` (público): consulta precios y disponibilidad vigentes en Catálogo.
   - `GET /api/carrito`, `PUT /api/carrito/items/<producto_id>`, `DELETE /api/carrito/items/<producto_id>`, `POST /api/carrito/combinar`: gestión del carrito persistente para `CLIENTE` activo.
3. **Checkout y órdenes (`POST /api/checkout`, `GET /api/ordenes/<orden_id>`):**
   - Exige cabecera `Idempotency-Key` para evitar duplicación de órdenes.
   - Recalcula el total contra Catálogo (responde `409 precio_cambiado` si difiere de `total_esperado`).
   - Reserva el inventario en Catálogo antes de persistir la orden en estado `PENDIENTE_PAGO` con vigencia de **15 minutos**.
   - Guarda snapshot histórico de líneas (nombre, precio unitario, cantidad, subtotal).
4. **Cliente HTTP e inventario (`catalogo_client.py`, `inventario.py`):**
   - Se comunica por HTTP (timeout de 5 s) con Catálogo usando `X-Service-Token` para consultar, reservar, confirmar y liberar stock.
5. **Pagos con Webpay Plus (`pagos.py`):**
   - `POST /api/pagos/iniciar`: verifica que la reserva no esté vencida y crea transacción en `IntegrationType.TEST` (solo CLP).
   - `GET/POST /api/pagos/webpay/retorno`: confirma o rechaza la transacción con Webpay (bloqueo `select_for_update`), consolida o libera stock en Catálogo y redirige a `FRONTEND_RESULT_URL?orden=<id>`.
   - `POST /api/pagos/<orden_id>/reverificar`: reconsulta pagos en estado `POR_VERIFICAR` o `CONFIRMACION_PENDIENTE`.
6. **Conciliación (`conciliacion.py`) y revisión administrativa:**
   - Comando idempotente `python manage.py conciliar_ordenes [--limite N]` para resolver órdenes vencidas o con pagos pendientes.
   - Endpoints admin: `GET /api/admin/ordenes`, `GET /api/admin/ordenes/{id}`, `POST /api/admin/ordenes/{id}/revision`.
7. **Notificaciones (`notificaciones.py`):**
   - Envía correos de confirmación (`CONFIRMACION_CLIENTE` y `CONFIRMACION_ADMIN`) cuando una orden pasa a `CONFIRMADA`, con control de duplicados y reintento mediante `python manage.py reintentar_notificaciones [--incluir-fallidas]`.

### 4.3 Servicio de Catálogo (`catalogo-service`)
Proyecto Django (`catalogo/`) con la aplicación `productos/`:

1. **Endpoints públicos (solo lectura):**
   - `GET /api/health` y `GET /api/health/mongo`: verificación de estado del servicio y lectura en MongoDB.
   - `GET /api/productos`: listado paginado (`page`, `page_size` 1–50) de productos activos con filtros (`categoria`, `precio_min`, `precio_max`, `disponible=true`, `orden`).
   - `GET /api/categorias`: listado de categorías activas.
   - `GET /api/productos/<producto_id>`: detalle completo con galería de imágenes y `stock_disponible` (`stock_fisico - stock_reservado`).
2. **Endpoints administrativos (`/api/admin/...`):**
   - Validan token Bearer contra Gestión (`ADMIN` activo).
   - CRUD de productos y categorías. `PATCH /api/admin/productos/<producto_id>` protege los campos `stock_fisico`, `stock_reservado` y `historial_ajustes`.
   - **Ajustes manuales de inventario:** `POST /api/admin/productos/<producto_id>/ajustes` y `GET /api/admin/productos/<producto_id>/ajustes` permiten modificar `stock_fisico` (entero `0` a `2147483647`, nunca menor al `stock_reservado`) con motivo obligatorio (hasta 500 caracteres) y auditoría atómica en `historial_ajustes`.
3. **Endpoints internos (`/api/interno/...`):**
   - Autenticados con `X-Service-Token`.
   - `POST /api/interno/productos/consulta/`, `POST /api/interno/reservas/`, `GET /api/interno/reservas/<orden_id>/`, `POST /api/interno/reservas/<orden_id>/confirmar/`, `POST /api/interno/reservas/<orden_id>/liberar/`.

### 4.4 Frontend Web (`todo_balato_react`)
Aplicación SPA en React (`src/main.jsx` enruta `/admin` a `AdminPage.jsx` y el resto a `App.jsx`):
- **Páginas públicas:** `Home.jsx`, `QuienesSomos.jsx`, `Catalog.jsx`, `ProductDetail.jsx`, `Contacto.jsx`.
- **Autenticación y cuenta:** `AuthPage.jsx`, `ActivateAccountPage.jsx` (`/activar?token=...`), `ResetPasswordPage.jsx` (`/restablecer-password?token=...`).
- **Carrito y compra:** `CartPage.jsx`, `CheckoutPage.jsx`, `WebpayRetornoPage.jsx` (`/pago/resultado` o `/retorno-webpay`).
- **Panel Administrativo (`/admin`):** `AdminPage.jsx` integrado con `AdminContenidos.jsx`, `AdminUsuarios.jsx` y `AdminOrdenes.jsx`.
- **Servicios de API (`src/services/`):** `django.js` (auth, carrito, checkout, pagos), `adminApi.js` (gestión administrativa), `contenidos.js`, `contacto.js`.
- **Utilidades (`src/utils/`):** `tema.js` (aplica variables CSS del tema activo), `formato.js` (moneda CLP/fechas), `webpay.js` (redirección por formulario POST a Webpay).

---

## 5. Configuración del entorno

> [!CAUTION]
> **Seguridad:** Nunca subas archivos `.env` o `.env.local` al repositorio ni compartas contraseñas, tokens o cadenas de conexión reales en documentación. Usa siempre `.env.example` como plantilla.

### 5.1 Procedimiento para establecer credenciales y variables
1. Para cada servicio backend (`gestion-service`, `comercio-service`, `catalogo-service`), crea un entorno virtual e instala dependencias:
   ```powershell
   cd todo_balato_services\<servicio>
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   Copy-Item .env.example .env
   ```
   *(Si PowerShell bloquea scripts, ejecuta previamente `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` o usa CMD con `venv\Scripts\activate.bat`.)*
2. En el frontend (`todo_balato_react/`):
   ```powershell
   cd todo_balato_react
   npm install
   Copy-Item .env.example .env.local
   ```
3. Genera claves aleatorias seguras para `JWT_SIGNING_KEY`, `DJANGO_SECRET_KEY` y `CATALOGO_SERVICIO_TOKEN` (por ejemplo con `python -c "import secrets; print(secrets.token_urlsafe(48))"`).
4. Solicita al responsable del proyecto, por un canal seguro, las credenciales de bases de datos (PostgreSQL/Neon y MongoDB Atlas), sandbox de Webpay Plus y servidor SMTP (si aplica) y reemplaza los valores de ejemplo en cada `.env`.
5. Verifica que las claves compartidas coincidan exactamente:
   - `JWT_SIGNING_KEY` debe ser **idéntica** en `gestion-service\.env` y `comercio-service\.env`.
   - `CATALOGO_SERVICIO_TOKEN` debe ser **idéntica** en `catalogo-service\.env` y `comercio-service\.env`.

### 5.2 Variables de entorno por componente

#### Frontend (`todo_balato_react/.env.local`)
| Variable | Ejemplo local | Descripción |
|---|---|---|
| `VITE_GESTION_API_URL` | `http://127.0.0.1:8000/api` | URL base de la API de Gestión |
| `VITE_COMERCIO_API_URL` | `http://127.0.0.1:8001/api` | URL base de la API de Comercio |
| `VITE_CATALOGO_API_URL` | `http://127.0.0.1:8002/api` | URL base de la API de Catálogo |

#### Gestión (`todo_balato_services/gestion-service/.env`)
| Variable | Descripción |
|---|---|
| `GESTION_DATABASE_URL` | Cadena de conexión PostgreSQL (`postgresql://<usuario>:<clave>@<host>:<puerto>/gestion_db?sslmode=require`) |
| `JWT_SIGNING_KEY` | Clave secreta compartida con Comercio para firmar y validar JWT |
| `FRONTEND_URL` | URL base del frontend para enlaces de correo (local: `http://localhost:5173`) |
| `EMAIL_BACKEND` | Backend de correo (`django.core.mail.backends.console.EmailBackend` en local o `...smtp.EmailBackend` en producción) |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_TIMEOUT` | Parámetros del servidor SMTP (`587`, `True`, `10`) |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Credenciales del servidor SMTP |
| `DEFAULT_FROM_EMAIL` | Remitente de los correos salientes |

#### Comercio (`todo_balato_services/comercio-service/.env`)
| Variable | Descripción |
|---|---|
| `COMERCIO_DATABASE_URL` | Cadena de conexión PostgreSQL (`comercio_db`) o `sqlite:///comercio_db.sqlite3` en local |
| `JWT_SIGNING_KEY` | Debe coincidir exactamente con la de Gestión |
| `GESTION_URL` | URL base de Gestión (local: `http://127.0.0.1:8000`) |
| `CATALOGO_API_URL` | URL base de Catálogo (local: `http://localhost:8002/api`) |
| `CATALOGO_SERVICIO_TOKEN` | Token compartido con Catálogo para cabecera `X-Service-Token` |
| `WEBPAY_COMMERCE_CODE` | Código de comercio de pruebas de Webpay Plus |
| `WEBPAY_API_KEY` | API Key de pruebas de Webpay Plus |
| `WEBPAY_RETURN_URL` | URL de retorno en Comercio (`http://127.0.0.1:8001/api/pagos/webpay/retorno`) |
| `FRONTEND_RESULT_URL` | URL del frontend tras el pago (`http://localhost:5173/pago/resultado`) |
| `EMAIL_*`, `DEFAULT_FROM_EMAIL` | Configuración de correo para confirmaciones de compra |
| `ADMIN_NOTIFICATION_EMAIL` | Correo de destino para avisos administrativos de compra |
| `NOTIFICACION_MAX_INTENTOS` | Número máximo de reintentos de envío de correo (por defecto `3`) |

#### Catálogo (`todo_balato_services/catalogo-service/.env`)
| Variable | Descripción |
|---|---|
| `CATALOGO_MONGO_URI` | URI privada de conexión a MongoDB Atlas o instancia local |
| `CATALOGO_DB_NAME` | Nombre de la base de datos en MongoDB (`catalogo_db`) |
| `CATALOGO_RESERVAS_COLLECTION` | Nombre de la colección de reservas (por defecto `reservas`) |
| `CATALOGO_SERVICIO_TOKEN` | Token compartido con Comercio para endpoints `/api/interno/*` |
| `DJANGO_SECRET_KEY` | Clave secreta obligatoria de Django para este servicio |
| `DJANGO_DEBUG` | `True` solo en desarrollo local; `False` en producción |
| `DJANGO_ALLOWED_HOSTS` | Hosts permitidos separados por coma (`127.0.0.1,localhost`) |
| `CORS_ALLOWED_ORIGINS` | Orígenes permitidos para React (`http://localhost:5173,http://127.0.0.1:5173`) |
| `GESTION_API_URL` | URL base de Gestión para validar permisos de `ADMIN` (por defecto `http://127.0.0.1:8000/api`) |

---

## 6. Configuración de la base de datos

### 6.1 PostgreSQL (`gestion_db` y `comercio_db`)

Si utilizas PostgreSQL local en lugar de un servicio administrado (como Neon), crea bases de datos y usuarios dedicados con privilegios mínimos:

```sql
-- Conectado como superusuario (ej. postgres)
CREATE USER gestion_user WITH PASSWORD '<clave_segura_gestion>';
CREATE DATABASE gestion_db OWNER gestion_user;
GRANT ALL PRIVILEGES ON DATABASE gestion_db TO gestion_user;

CREATE USER comercio_user WITH PASSWORD '<clave_segura_comercio>';
CREATE DATABASE comercio_db OWNER comercio_user;
GRANT ALL PRIVILEGES ON DATABASE comercio_db TO comercio_user;
```

> [!NOTE]
> `gestion-service/gestion/settings.py` configura `ssl_require=True` por defecto en `dj_database_url.parse`. Si usas PostgreSQL local sin SSL, asegúrate de configurar SSL o ajustar la cadena/configuración local según tu entorno. En Comercio, `ssl_require` se desactiva automáticamente si la URL comienza con `sqlite`.

#### Ejecución de migraciones y carga de datos iniciales

1. **En `gestion-service`:**
   ```powershell
   cd todo_balato_services\gestion-service
   .\venv\Scripts\Activate.ps1
   python manage.py migrate
   python manage.py cargar_datos_iniciales
   python manage.py createsuperuser
   ```
   - `migrate`: crea las tablas de `usuarios`, `contenidos`, `contacto` y `token_blacklist`.
   - `cargar_datos_iniciales`: inserta de forma idempotente los 4 temas visuales (`balato-clasico` activo por defecto) y los 14 contenidos iniciales de `inicio`, `contacto` y `quienes-somos`.
   - `createsuperuser`: crea de forma interactiva la primera cuenta con rol `ADMIN`.

2. **En `comercio-service`:**
   ```powershell
   cd todo_balato_services\comercio-service
   .\venv\Scripts\Activate.ps1
   python manage.py migrate
   ```
   - `migrate`: crea las tablas de carrito guardado, órdenes, líneas, pagos, notificaciones y revisiones administrativas.

### 6.2 MongoDB (`catalogo_db`)

`catalogo-service` no utiliza migraciones de Django (`DATABASES = {}`). La base `catalogo_db` en MongoDB contiene tres colecciones principales:

| Colección | Validación e índices | Descripción |
|---|---|---|
| `productos` | `$jsonSchema` + `$expr` (`strict` / `error`). Índices: `_id_`, `activo_1_categoria_id_1` | Exige 13 campos obligatorios (`_id`, `nombre`, `descripcion`, `precio >= 1`, `moneda: "CLP"`, `stock_fisico >= 0`, `stock_reservado >= 0`, `categoria_id`, 4–6 `imagenes` con `url` `^https?://` y `alt`, `activo`, `version >= 1`, `creado_en`, `actualizado_en`) y regla `$stock_reservado <= $stock_fisico`. Soporta `historial_ajustes`. |
| `categorias` | `$jsonSchema` (`strict` / `error`). Índice: `_id_` | Exige `_id` (`^[a-z0-9-]+$`), `nombre` (2–60 caracteres), `descripcion` opcional (máx. 200), `orden >= 0` y `activa` booleano. |
| `reservas` | Índice único en `orden_id` | Registra reservas atómicas (`RESERVADA`, `CONFIRMADA`, `LIBERADA`). |

Para verificar la conectividad y validadores contra MongoDB Atlas (con `.env` configurado en `catalogo-service`):
```powershell
cd todo_balato_services\catalogo-service
.\venv\Scripts\python.exe scripts\verificar_validaciones_mongo.py
```

### 6.3 Puesta en marcha completa en local
Abre 4 terminales independientes:
1. **Gestión:** `cd todo_balato_services\gestion-service` → activar `venv` → `python manage.py runserver 127.0.0.1:8000`
2. **Comercio:** `cd todo_balato_services\comercio-service` → activar `venv` → `python manage.py runserver 127.0.0.1:8001`
3. **Catálogo:** `cd todo_balato_services\catalogo-service` → activar `venv` → `python manage.py runserver 127.0.0.1:8002`
4. **Frontend:** `cd todo_balato_react` → `npm run dev` (disponible en `http://localhost:5173`)

---

## 7. Manuales de usuario

### 7.1 Tienda Pública (Visitantes y Clientes)

1. **Inicio y Navegación:**
   - En la página principal se muestran el banner, eslogan, categorías y productos destacados configurados desde el panel administrativo.
   - Usa la barra superior (`Navbar`) para navegar entre **Inicio**, **Quiénes somos**, **Catálogo**, **Contacto**, **Cuenta** y **Carrito**, o utiliza el buscador para filtrar productos por texto.
2. **Catálogo y Detalle de Producto:**
   - En **Catálogo**, filtra por categoría, rango de precio, disponibilidad u orden (`recientes`, menor/mayor precio, orden alfabético).
   - Haz clic en un producto para abrir su ficha completa con galería de imágenes, descripción y stock disponible.
   - Si el producto está disponible, pulsa **Agregar al carrito** (los productos agotados muestran el botón deshabilitado).
3. **Contacto:**
   - En la sección **Contacto**, completa nombre, correo electrónico y mensaje, y presiona **Enviar** para registrar tu consulta.

### 7.2 Gestión de Cuenta de Cliente

1. **Registro y Activación:**
   - Ve a **Cuenta** → pestaña de registro e ingresa nombre, apellido, correo y contraseña.
   - La cuenta se crea en estado `PENDIENTE`. Revisa tu correo (o la consola de `gestion-service` en entorno local) y haz clic en el enlace `/activar?token=...` (vigente por 24 horas).
   - Si el enlace expiró, puedes solicitar un reenvío desde la pantalla de cuenta.
2. **Inicio de Sesión y Combinación de Carrito:**
   - Ingresa con tu correo y contraseña una vez activada la cuenta.
   - Si agregaste productos antes de iniciar sesión, el sistema combina automáticamente tu carrito anónimo con tu carrito guardado en el servidor.
3. **Recuperación de Contraseña:**
   - Si olvidaste tu clave, solicita el enlace de recuperación indicando tu correo. Abre el enlace `/restablecer-password?token=...` (vigente por 1 hora) e ingresa tu nueva contraseña.

### 7.3 Carrito, Checkout y Pago con Webpay Plus

1. **Revisión del Carrito:**
   - Ingresa al **Carrito** desde el icono superior. Puedes aumentar/disminuir cantidades o eliminar productos.
   - El sistema recalcula precios y disponibilidad en tiempo real contra Catálogo. Si un producto no tiene stock o fue desactivado, se mostrará el aviso correspondiente y se bloqueará el pago hasta corregirlo.
2. **Checkout y Creación de Orden:**
   - Haz clic en **Ir a pagar** (requiere sesión de `CLIENTE` activo).
   - Revisa el resumen y presiona **Confirmar orden / Pagar**. El sistema reserva el stock durante **15 minutos** y te redirige al formulario de **Webpay Plus**.
   - Si el precio de algún producto cambió antes de confirmar, el sistema te informará el nuevo total para que confirmes antes de continuar.
3. **Resultado del Pago:**
   - Tras completar o anular el pago en Webpay, regresarás automáticamente a la tienda (`/pago/resultado?orden=...`), donde verás el estado final (`CONFIRMADA`, `RECHAZADA`, `CANCELADA`, etc.) y podrás consultar o reverificar el estado si quedó pendiente.

### 7.4 Panel Administrativo (`/admin`)

Accede ingresando a `http://localhost:5173/admin` con una cuenta con rol `ADMIN` y estado `ACTIVO`. El panel se divide en 6 pestañas:

1. **Productos:**
   - **Crear / Editar:** Completa nombre, descripción, precio (CLP entero), stock físico inicial (solo al crear), categoría y entre 4 y 6 imágenes con URL `http(s)` y texto alternativo.
   - **Desactivar:** Permite ocultar un producto del catálogo público sin eliminar su historial.
   - **Ajustar inventario:** Haz clic en **Ajustar inventario** sobre un producto para visualizar su stock físico, reservado y disponible; ingresa el nuevo stock físico (no puede ser menor al reservado) y un motivo obligatorio. En la misma vista se despliega el historial de auditoría.
2. **Categorías:**
   - Crea nuevas categorías (identificador en minúsculas/guiones, nombre y orden) o edita las existentes.
3. **Mensajes de contacto:**
   - Lista los mensajes enviados desde el formulario público y permite abrir el detalle completo de cada mensaje.
4. **Contenidos y tema:**
   - Selecciona uno de los 4 temas visuales disponibles (`balato-clasico`, `balato-crema`, `balato-oscuro`, `balato-contraste`) y guarda el cambio.
   - Edita textos, imágenes y enlaces de las páginas `inicio`, `contacto` y `quienes-somos`.
5. **Usuarios:**
   - Lista todas las cuentas registradas, permite crear cuentas activas (`CLIENTE` o `ADMIN`), editar datos/rol, **Bloquear** o **Desbloquear** cuentas (el bloqueo revoca inmediatamente las sesiones activas).
   - **Importación masiva CSV:** Selecciona un archivo `.csv` UTF-8 (máximo 5 MB y 1000 filas) con encabezado `nombre,apellido,correo,password,rol`. Al finalizar, puedes descargar el informe de filas aceptadas y rechazadas.
6. **Pedidos:**
   - Consulta los pedidos paginados con filtros por estado, rango de fechas (`YYYY-MM-DD`) o marca de **solo atención** (pedidos en `CONFIRMACION_PENDIENTE`, `REVISION_REQUERIDA`, o con pagos `POR_VERIFICAR` / `INCONSISTENTE`).
   - Abre el detalle de un pedido y usa la acción de **Revisión / Conciliación** para consultar Webpay y actualizar el estado de la orden o reserva de inventario, dejando registro de auditoría.
