# Todo Balato — Plataforma E-Commerce

Plataforma web de comercio electrónico desarrollada para el proyecto de **Solemne 02**, construida con **React + Vite** en el frontend y **tres microservicios independientes en Django REST Framework**, con persistencia aislada en **PostgreSQL (Neon)** y **MongoDB Atlas**, e integración de pagos con **Webpay Plus (sandbox)** sin cobros reales.

---

## 1. Equipo y responsabilidades

| Escuadrón | Integrante | Rol | Áreas principales |
|---|---|---|---|
| **Escuadrón 1** | **Danko Gangas** | Scrum Master / Encargado de Git | Contenidos y temas (DEA-35), validaciones e inventario de catálogo (DEA-32), correos de confirmación (DEA-52), pruebas integrales y entrega (DEA-57) |
| **Escuadrón 1** | **Fabián Román** | Desarrollador | Gestión de usuarios e importación CSV (DEA-53), validación de carrito y órdenes seguras (DEA-47), consulta de órdenes del cliente (DEA-50), recuperación de contraseña en React |
| **Escuadrón 2** | **Jean Montenegro** | Encargado de Backend | Activación de cuentas y recuperación de contraseña en Gestión (DEA-44), integración Webpay Plus en Comercio (DEA-48), pantallas de pago y retorno Webpay en React (DEA-51) |
| **Escuadrón 2** | **Benjamín Contreras** | Quality Assurance (QA) | Operaciones internas atómicas de reservas en Catálogo (DEA-42), conciliación de reservas vencidas y pagos pendientes (DEA-49) |
| **Escuadrón 3** | **Benjamín Herrera** | Encargado de Frontend | Ajustes de inventario con historial (DEA-43), cliente HTTP Comercio → Catálogo (DEA-46), pantalla administrativa de pedidos y revisión/conciliación (DEA-54) |
| **Escuadrón 3** | **José Véliz** | Desarrollador | Carrito persistente y combinación al iniciar sesión (DEA-45), integración de Inicio con Catálogo y Gestión (DEA-55), publicación segura y operación en la nube (DEA-56) |

---

## 2. Contexto, alcance y mejoras

- **Rubro:** tienda minorista multiproducto (*Todo Balato*) en pesos chilenos (**CLP**).
- **Páginas implementadas:** Inicio, Catálogo (paginado a 25 productos por página, filtros por categoría, búsqueda y rango hasta $100.000 CLP), Detalle de producto (galería de 4 a 6 imágenes), Carrito, Cuenta (registro, login, activación `/activar`, recuperación `/restablecer-password`), Checkout y retorno Webpay (`/pago/resultado`), Contacto, Quiénes somos, Página 404 (`NotFoundPage`) y Panel Administrativo (`/admin`).
- **Administración sin tocar código:** textos, banners, enlaces y **4 temas visuales** (`balato-clasico`, `balato-crema`, `balato-oscuro`, `balato-contraste`), productos, categorías, ajustes de stock con historial, mensajes de contacto, usuarios/CSV y revisión de pedidos.
- **Fuera de alcance (según enunciado):** despacho/logística, facturación electrónica, cupones, valoraciones y multimoneda.

---

## 3. Arquitectura, servicios y propiedad de datos

Ningún servicio accede directamente a la base de datos de otro. Toda integración ocurre mediante APIs REST sobre HTTPS, autenticación **JWT** compartida (verificada en vivo contra Gestión) y cabecera interna **`X-Service-Token`** entre Comercio y Catálogo.

```text
                       ┌──────────────────────────────────────┐
                       │     Frontend React + Vite (SPA)      │
                       │  https://proyecto-desarrollo-kn6o... │
                       └──────┬───────────┬────────────┬──────┘
                              │           │            │
            HTTPS / JWT       │           │ HTTPS      │ HTTPS / JWT
                              ▼           ▼            ▼
                 ┌─────────────────┐ ┌──────────┐ ┌─────────────────┐
                 │ gestion-service │ │ catalogo │ │ comercio-service│
                 │   (Django DRF)  │◄┤ -service │◄┤   (Django DRF)  │
                 └────────┬────────┘ │ (DRF)    │ └────────┬────────┘
                          │          └────┬─────┘          │
                          │    X-Service-Token (HTTPS)     │
                          ▼               ▼                ▼
                 ┌─────────────────┐ ┌──────────┐ ┌─────────────────┐
                 │ PostgreSQL Neon │ │ MongoDB  │ │ PostgreSQL Neon │
                 │   gestion_db    │ │  Atlas   │ │   comercio_db   │
                 │   (16 tablas)   │ │catalogo_ │ │   (18 tablas)   │
                 └─────────────────┘ │db (3 col)│ └────────┬────────┘
                                     └──────────┘          │
                                                           ▼
                                                  Webpay Plus (TEST)
                                                  + Proveedor SMTP
```

| Servicio | Carpeta | Base de datos | Responsabilidad |
|---|---|---|---|
| **Frontend** | [`todo_balato_react/`](./todo_balato_react/README.md) | Navegador (`localStorage` solo carrito anónimo) | Interfaz pública y panel `/admin` |
| **Gestión** | [`todo_balato_services/gestion-service/`](./todo_balato_services/gestion-service/README.md) | PostgreSQL — `gestion_db` (Neon) | Usuarios, JWT/blacklist, activación, recuperación, contenidos, temas y contacto |
| **Catálogo** | [`todo_balato_services/catalogo-service/`](./todo_balato_services/catalogo-service/README.md) | MongoDB Atlas — `catalogo_db` | Categorías, productos, galería, ajustes de stock y reservas atómicas (`categorias`, `productos`, `reservas`) |
| **Comercio** | [`todo_balato_services/comercio-service/`](./todo_balato_services/comercio-service/README.md) | PostgreSQL — `comercio_db` (Neon) | Carrito autenticado, checkout idempotente, órdenes con snapshot, Webpay Plus, conciliación, revisiones admin y correos |

---

## 4. Versiones, compatibilidad y prerrequisitos

- **Python:** `3.13.x` · **Node.js:** `20 LTS+` / `npm 10+` · **Navegadores:** Chrome y Firefox estables (probado en `360px`, `768px` y `1440px`).
- **Frontend:** `react ^19.3.1`, `react-dom ^19.3.1`, `vite ^8.3.4`, `eslint ^10.13.0`.
- **Backend común:** `Django 6.1.2`, `djangorestframework 3.18.3`, `django-cors-headers 4.9.0`, `python-dotenv 1.2.4`, `gunicorn`.
- **Backend específico:** `djangorestframework-simplejwt 5.5.1`, `dj-database-url 3.1.2`, `psycopg2-binary 2.9.13` (Gestión y Comercio); `pymongo 4.19.0` (Catálogo); `requests 2.34.2`, `transbank-sdk 6.1.0` (Comercio).
- **Cuentas externas requeridas:** Neon (2 bases PostgreSQL), MongoDB Atlas (`catalogo_db`), cuenta SMTP (ej. Gmail con App Password) y credenciales sandbox de Transbank Webpay Plus.

---

## 5. Instalación desde clon limpio (local)

Cada servicio Django usa su propio entorno virtual (`venv`) y su propio `.env` creado a partir de `.env.example`.

```bash
git clone https://github.com/Dankiino/Proyecto_desarrollo.git
cd Proyecto_desarrollo
```

### 5.1 Gestión (puerto sugerido `8000`)
```bash
cd todo_balato_services/gestion-service
python -m venv venv
# Windows: venv\Scripts\activate  |  macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

### 5.2 Comercio (puerto sugerido `8001`)
```bash
cd todo_balato_services/comercio-service
python -m venv venv
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver 127.0.0.1:8001
```

### 5.3 Catálogo (puerto sugerido `8002`)
```bash
cd todo_balato_services/catalogo-service
python -m venv venv
pip install -r requirements.txt
cp .env.example .env
python manage.py runserver 127.0.0.1:8002
```

### 5.4 Frontend React (puerto `5173`)
```bash
cd todo_balato_react
npm ci
cp .env.example .env.local
npm run dev -- --strictPort
```

---

## 6. Variables de entorno (sin secretos)

No existen contraseñas ni claves reales en el repositorio. Consulta cada `.env.example` y la tabla detallada de [`DESPLIEGUE.md`](./DESPLIEGUE.md):

- **React (`.env.local`):** `VITE_GESTION_API_URL`, `VITE_COMERCIO_API_URL`, `VITE_CATALOGO_API_URL`.
- **Gestión (`.env`):** `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `GESTION_DATABASE_URL`, `JWT_SIGNING_KEY`, `FRONTEND_URL`, `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`.
- **Catálogo (`.env`):** `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CATALOGO_MONGO_URI`, `CATALOGO_DB_NAME`, `CATALOGO_RESERVAS_COLLECTION`, `GESTION_API_URL`, `CATALOGO_SERVICIO_TOKEN`.
- **Comercio (`.env`):** `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `COMERCIO_DATABASE_URL`, `JWT_SIGNING_KEY`, `GESTION_URL`, `CATALOGO_API_URL`, `CATALOGO_SERVICIO_TOKEN`, `WEBPAY_COMMERCE_CODE`, `WEBPAY_API_KEY`, `WEBPAY_RETURN_URL`, `FRONTEND_RESULT_URL`, `EMAIL_*`, `ADMIN_NOTIFICATION_EMAIL`, `NOTIFICACION_MAX_INTENTOS`.

> `JWT_SIGNING_KEY` debe coincidir exactamente entre **Gestión** y **Comercio**; `CATALOGO_SERVICIO_TOKEN` debe coincidir exactamente entre **Catálogo** y **Comercio**.

---

## 7. Datos iniciales y primer administrador seguro

En `gestion-service` (con `.env` configurado):
```bash
python manage.py migrate
python manage.py cargar_contenidos_iniciales
python manage.py createsuperuser
```
- `cargar_contenidos_iniciales` es idempotente: crea los 4 temas visuales y los 14 bloques iniciales de Inicio, Quiénes somos y Contacto sin sobrescribir cambios previos.
- `createsuperuser` crea el primer usuario con `rol="ADMIN"`, `estado="ACTIVO"` y contraseña hasheada con PBKDF2. El registro público nunca permite crear administradores.
- En `catalogo-service`, para comprobar validadores `$jsonSchema` e índices en MongoDB Atlas sin dejar residuos:
  ```bash
  python scripts/verificar_validaciones_mongo.py
  ```

---

## 8. Pruebas, estados, reservas e idempotencia

### 8.1 Resultados de suites automatizadas
| Módulo | Comando de ejecución | Resultado |
|---|---|---|
| **Gestión** | `GESTION_DATABASE_URL=sqlite:///:memory: python manage.py test` | **45/45 OK** |
| **Catálogo** | `python manage.py test productos` | **27/27 OK** |
| **Comercio** | `COMERCIO_DATABASE_URL=sqlite:///:memory: python manage.py test ordenes` | **81/81 OK** |
| **React (lint + build)** | `npm run lint && npm run build` | **0 errores / Build OK** |

### 8.2 Estados, reservas e idempotencia
- **Órdenes (`Orden.estado`):** `PENDIENTE_PAGO`, `CONFIRMACION_PENDIENTE`, `CONFIRMADA`, `RECHAZADA`, `CANCELADA`, `VENCIDA`, `REVISION_REQUERIDA`.
- **Pagos (`Pago.estado`):** `PENDIENTE`, `APROBADO`, `RECHAZADO`, `CANCELADO`, `POR_VERIFICAR`, `INCONSISTENTE`.
- **Reservas en MongoDB:** `RESERVADA` (sube `stock_reservado`), `CONFIRMADA` (descuenta `stock_fisico` y `stock_reservado`), `LIBERADA` (devuelve `stock_reservado`). Vigencia de 15 minutos antes de conciliación.
- **Idempotencia:** checkout requiere cabecera `Idempotency-Key` (reintento del mismo pedido devuelve la misma orden; distinto pedido devuelve `409 conflicto`); reservas se indexan por `orden_id`; retornos repetidos de Webpay se bloquean con `select_for_update`; correos tienen restricción única `(orden, tipo)`.

---

## 9. URLs desplegadas, plataformas y persistencia

Documentación completa de operación en [`DESPLIEGUE.md`](./DESPLIEGUE.md) y blueprint en [`render.yaml`](./render.yaml).

| Componente | Plataforma | URL Pública (HTTPS) |
|---|---|---|
| Frontend React | Render Static Site | `https://proyecto-desarrollo-kn6o.onrender.com` |
| Servicio Gestión | Render Web Service | `https://todo-balato-gestion.onrender.com` (`/api/health`, `/api/health/db`) |
| Servicio Catálogo | Render Web Service | `https://todo-balato-catalogo.onrender.com` (`/api/health`, `/api/health/mongo`) |
| Servicio Comercio | Render Web Service | `https://todo-balato-comercio.onrender.com` (`/api/health`, `/api/health/db`, `/api/health/catalogo`) |
| Bases de datos | Neon PostgreSQL + MongoDB Atlas | Conexión privada con TLS (`sslmode=require` / `mongodb+srv`) |

- **Cuotas / comportamiento del plan gratuito:** los servicios gratuitos de Render entran en reposo tras inactividad y pueden tardar ~30–50 s en la primera solicitud (*cold start*); las bases en Neon y Atlas mantienen la persistencia independientemente de reinicios.

---

## 10. Logs, reintentos, respaldos y recuperación

- **Logs sanitizados:** los 3 servicios registran eventos críticos y fallos sin imprimir contraseñas, `token_ws` ni credenciales.
- **Conciliación de reservas vencidas y pagos interrumpidos (DEA-49):**
  ```bash
  python manage.py conciliar_ordenes
  ```
  También ejecutable por pedido desde `/admin` → **Pedidos** → **Comprobar pago y pedido** (DEA-54), dejando trazabilidad en `ordenes_revisionadministrativa`.
- **Reintento de correos de confirmación (DEA-52):**
  ```bash
  python manage.py reintentar_notificaciones
  python manage.py reintentar_notificaciones --incluir-fallidas
  ```
- **Respaldos:** Neon ofrece *point-in-time recovery* / snapshots sobre `gestion_db` y `comercio_db`, y MongoDB Atlas permite respaldos/exportación (`mongodump`) de `catalogo_db`.

---

## 11. Trazabilidad y limitaciones conocidas

- **Documentación detallada por componente:**
  - [`todo_balato_react/README.md`](./todo_balato_react/README.md)
  - [`todo_balato_services/gestion-service/README.md`](./todo_balato_services/gestion-service/README.md)
  - [`todo_balato_services/catalogo-service/README.md`](./todo_balato_services/catalogo-service/README.md)
  - [`todo_balato_services/comercio-service/README.md`](./todo_balato_services/comercio-service/README.md)
  - [`DESPLIEGUE.md`](./DESPLIEGUE.md)
- **Limitaciones conocidas declaradas:**
  1. **Reintento de correos fallidos (`RF-37`):** se ejecuta mediante el comando idempotente `manage.py reintentar_notificaciones` y es auditable desde el panel nativo de Django en Comercio; no cuenta con un botón dedicado dentro de la pestaña *Pedidos* de React.
  2. **Idempotencia del proveedor SMTP:** la aplicación garantiza unicidad por `(orden, tipo)` en `ordenes_notificacion`, pero ante un timeout posterior a la aceptación del servidor SMTP externo el proveedor no provee clave de idempotencia propia.
  3. **Historial de compras del cliente:** se cumple `RF-35` (consulta segura de resumen y estado por ID de orden propia); un listado histórico paginado en "Mi cuenta" queda como mejora opcional futura.
  4. **Cold start en plan gratuito de Render:** la primera petición tras inactividad puede demorar mientras despiertan los contenedores.

---

## 12. Procedencia y licencias de recursos

- Código fuente desarrollado íntegramente por el equipo de **Todo Balato** con fines académicos.
- Dependencias de software libre bajo licencias permisivas (BSD, MIT y Apache 2.0: Django, DRF, React, Vite, PyMongo, Transbank SDK).
- Imágenes de productos referenciadas únicamente por URL pública con fines demostrativos académicos, sin uso comercial.
