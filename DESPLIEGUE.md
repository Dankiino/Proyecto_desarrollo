# Guía de publicación y operación segura — Todo Balato (DEA-56)

Esta guía documenta dónde se publica cada componente de **Todo Balato**, cómo configurar sus variables y secretos fuera del repositorio, cómo desplegar y migrar sin perder datos, y cómo operar (revisar errores y reiniciar) los servicios en producción.

---

## 1. Arquitectura y direcciones públicas

| Componente | Carpeta | Plataforma | Dirección pública (HTTPS) |
|---|---|---|---|
| Frontend React | `todo_balato_react/` | **Render Static Site** | `https://proyecto-desarrollo-kn6o.onrender.com` |
| Servicio Gestión (Django) | `todo_balato_services/gestion-service/` | **Render** (`todo-balato-gestion`) | `https://todo-balato-gestion.onrender.com` |
| Servicio Catálogo (Django) | `todo_balato_services/catalogo-service/` | **Render** (`todo-balato-catalogo`) | `https://todo-balato-catalogo.onrender.com` |
| Servicio Comercio (Django) | `todo_balato_services/comercio-service/` | **Render** (`todo-balato-comercio`) | `https://todo-balato-comercio.onrender.com` |
| PostgreSQL (Gestión y Comercio) | — | **Neon** (`Gestion_Project` / `Comercio_project`) | Privada (`GESTION_DATABASE_URL` / `COMERCIO_DATABASE_URL`, con SSL) |
| MongoDB (Catálogo) | — | **MongoDB Atlas** (`todobalato`) | Privada (`CATALOGO_MONGO_URI`, colecciones existentes) |

> **Nota:** También se conserva `todo_balato_react/vercel.json` por si el equipo decide publicar el frontend en Vercel en el futuro. Ninguna contraseña ni token se incluye en este documento.

---

## 2. Reglas de seguridad obligatorias

- **Sin secretos en el repositorio:** ninguna contraseña, cadena de conexión, `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, `CATALOGO_SERVICIO_TOKEN`, clave SMTP ni API key de Webpay se guarda en Git ni en archivos `.env` subidos al repo. Todas se cargan directamente en el panel de variables de **Render** y **Vercel**.
- **Modo de depuración desactivado:** `DJANGO_DEBUG=False` en los tres servicios Django (ya es el valor por defecto en `settings.py` y en `render.yaml`).
- **Dominios y orígenes restringidos:**
  - `DJANGO_ALLOWED_HOSTS` permite únicamente el dominio propio del servicio en Render (sin `*`).
  - `CORS_ALLOWED_ORIGINS` y `CSRF_TRUSTED_ORIGINS` permiten únicamente la URL HTTPS exacta del frontend en Vercel (por ejemplo `https://proyecto-desarrollo-kn6o.onrender.com`).
- **HTTPS cifrado:** Vercel y Render proveen certificados TLS automáticos. Los 3 servicios Django habilitan `SECURE_PROXY_SSL_HEADER`, `DJANGO_SECURE_SSL_REDIRECT=True`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`, `X_FRAME_OPTIONS="DENY"` y `SECURE_CONTENT_TYPE_NOSNIFF=True` cuando `DJANGO_DEBUG=False`.
- **Comunicación privada Comercio → Catálogo:** se autentica por HTTPS mediante la cabecera `X-Service-Token` con el secreto compartido `CATALOGO_SERVICIO_TOKEN` (verificado con `hmac.compare_digest` en `catalogo-service/productos/servicio_auth.py`).

---

## 3. Variables de entorno por servicio (cargar fuera de Git)

### 3.1 Gestión (`todo-balato-gestion` en Render)
| Variable | Ejemplo / Valor en producción | Secreto |
|---|---|---|
| `DJANGO_DEBUG` | `False` | No |
| `DJANGO_SECURE_SSL_REDIRECT` | `True` | No |
| `DJANGO_SECRET_KEY` | Generada por Render (aleatoria, >= 50 caracteres) | **Sí** |
| `DJANGO_ALLOWED_HOSTS` | `todo-balato-gestion.onrender.com` | No |
| `CORS_ALLOWED_ORIGINS` | `https://proyecto-desarrollo-kn6o.onrender.com` | No |
| `CSRF_TRUSTED_ORIGINS` | `https://proyecto-desarrollo-kn6o.onrender.com` | No |
| `GESTION_DATABASE_URL` | URI PostgreSQL de **Neon** (`postgresql://...?sslmode=require`) | **Sí** |
| `JWT_SIGNING_KEY` | Clave aleatoria fuerte (**exactamente igual** a la de Comercio) | **Sí** |
| `FRONTEND_URL` | `https://proyecto-desarrollo-kn6o.onrender.com` | No |
| `EMAIL_BACKEND` | `django.core.mail.backends.smtp.EmailBackend` | No |
| `EMAIL_HOST` | Host SMTP del proveedor elegido | No |
| `EMAIL_PORT` | `587` | No |
| `EMAIL_USE_TLS` | `True` | No |
| `EMAIL_HOST_USER` | Usuario SMTP | **Sí** |
| `EMAIL_HOST_PASSWORD` | Contraseña / App Password SMTP | **Sí** |
| `DEFAULT_FROM_EMAIL` | `Todo Balato <no-reply@tu-dominio>` | No |

### 3.2 Catálogo (`todo-balato-catalogo` en Render)
| Variable | Ejemplo / Valor en producción | Secreto |
|---|---|---|
| `DJANGO_DEBUG` | `False` | No |
| `DJANGO_SECURE_SSL_REDIRECT` | `True` | No |
| `DJANGO_SECRET_KEY` | Generada por Render (distinta a Gestión y Comercio) | **Sí** |
| `DJANGO_ALLOWED_HOSTS` | `todo-balato-catalogo.onrender.com` | No |
| `CORS_ALLOWED_ORIGINS` | `https://proyecto-desarrollo-kn6o.onrender.com` | No |
| `CATALOGO_MONGO_URI` | URI `mongodb+srv://...` de **MongoDB Atlas** | **Sí** |
| `CATALOGO_DB_NAME` | `catalogo_db` | No |
| `CATALOGO_RESERVAS_COLLECTION` | `reservas` | No |
| `CATALOGO_SERVICIO_TOKEN` | Token aleatorio fuerte (**exactamente igual** al de Comercio) | **Sí** |

### 3.3 Comercio (`todo-balato-comercio` en Render)
| Variable | Ejemplo / Valor en producción | Secreto |
|---|---|---|
| `DJANGO_DEBUG` | `False` | No |
| `DJANGO_SECURE_SSL_REDIRECT` | `True` | No |
| `DJANGO_SECRET_KEY` | Generada por Render (distinta a Gestión y Catálogo) | **Sí** |
| `DJANGO_ALLOWED_HOSTS` | `todo-balato-comercio.onrender.com` | No |
| `CORS_ALLOWED_ORIGINS` | `https://proyecto-desarrollo-kn6o.onrender.com` | No |
| `CSRF_TRUSTED_ORIGINS` | `https://proyecto-desarrollo-kn6o.onrender.com` | No |
| `COMERCIO_DATABASE_URL` | URI PostgreSQL de **Neon** (`postgresql://...?sslmode=require`) | **Sí** |
| `JWT_SIGNING_KEY` | **Exactamente igual** a la configurada en Gestión | **Sí** |
| `GESTION_URL` | `https://todo-balato-gestion.onrender.com` | No |
| `CATALOGO_API_URL` | `https://todo-balato-catalogo.onrender.com/api` | No |
| `CATALOGO_SERVICIO_TOKEN` | **Exactamente igual** al configurado en Catálogo | **Sí** |
| `WEBPAY_COMMERCE_CODE` | Código de comercio Webpay **sandbox / integración** | **Sí** |
| `WEBPAY_API_KEY` | API Key de Webpay **sandbox / integración** | **Sí** |
| `WEBPAY_RETURN_URL` | `https://todo-balato-comercio.onrender.com/api/pagos/webpay/retorno` | No |
| `FRONTEND_RESULT_URL` | `https://proyecto-desarrollo-kn6o.onrender.com/pago/resultado` | No |

### 3.4 Frontend React (`todo_balato_react` en Render Static Site)
> No configurar ningún secreto en React (todo lo `VITE_*` queda público en el navegador).

| Variable | Valor en producción |
|---|---|
| `VITE_GESTION_API_URL` | `https://todo-balato-gestion.onrender.com/api` |
| `VITE_COMERCIO_API_URL` | `https://todo-balato-comercio.onrender.com/api` |
| `VITE_CATALOGO_API_URL` | `https://todo-balato-catalogo.onrender.com/api` |

Regla de reescritura SPA configurada en **Redirects/Rewrites** del Static Site: `/*` → `/index.html` (`Rewrite`).

---

## 4. Pasos de publicación

### Paso 1 — Bases de datos (Neon y MongoDB Atlas)
1. **Neon (PostgreSQL):** crea dos bases separadas (o dos proyectos/databases) para `gestion_db` y `comercio_db`, y copia sus URIs con `sslmode=require`.
2. **MongoDB Atlas:** verifica que el usuario de aplicación tenga permisos de lectura/escritura sobre `catalogo_db` y permite el acceso de red desde Render en *Network Access*. **No borres ni recrees las colecciones existentes** (`productos`, `categorias`, `reservas`).

### Paso 2 — Desplegar los 3 servicios Django en Render
1. En Render, elige **New → Blueprint** y conecta este repositorio (detectará automáticamente [`render.yaml`](./render.yaml)), o crea los 3 *Web Services* manualmente usando los valores de `render.yaml`.
2. Completa todas las variables marcadas con `sync: false` en el panel de Render.
3. Durante el build:
   - **Gestión** y **Comercio** ejecutan automáticamente `python manage.py migrate --noinput` sobre Neon.
   - **Catálogo** solo ejecuta `pip install -r requirements.txt` y se conecta a las colecciones existentes en MongoDB Atlas sin modificarlas ni borrarlas.
4. Si la base de **Gestión** está nueva, ejecuta una única vez desde el Shell o localmente apuntando a Neon:
   - `python manage.py cargar_datos_iniciales` (idempotente: solo inserta contenidos/temas faltantes).
   - `python manage.py createsuperuser` (para crear la cuenta `ADMIN` activa).

### Paso 3 — Desplegar React en Render Static Site
1. En Render, elige **+ New → Static Site**, conecta el repositorio y configura:
   - **Root Directory:** `todo_balato_react`
   - **Build Command:** `npm ci && npm run build`
   - **Publish Directory:** `dist`
2. Agrega las 3 variables `VITE_*_API_URL` apuntando a las URLs HTTPS de los 3 servicios Django y despliega.
3. En **Redirects/Rewrites**, agrega la regla `/*` → `/index.html` (`Rewrite`) para que `/admin`, `/activar` y `/pago/resultado` funcionen al recargar.
4. Copia la URL HTTPS final del frontend (`https://proyecto-desarrollo-kn6o.onrender.com`) y déjala en `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `FRONTEND_URL` y `FRONTEND_RESULT_URL` en los servicios Django de Render.

---

## 5. Verificación de rutas de estado y comunicación privada

Una vez publicados los servicios, comprueba estas rutas por HTTPS (ninguna expone contraseñas, tokens ni URIs):

1. `GET https://todo-balato-gestion.onrender.com/api/health` → `200 {"status": "ok", "service": "gestion-service"}`
2. `GET https://todo-balato-gestion.onrender.com/api/health/db` → `200 {"status": "ok", "service": "gestion-service", "database": "ok"}`
3. `GET https://todo-balato-catalogo.onrender.com/api/health` → `200 {"status": "ok", "service": "catalogo-service"}`
4. `GET https://todo-balato-catalogo.onrender.com/api/health/mongo` → `200` (solo conteo de colecciones, sin URI)
5. `GET https://todo-balato-comercio.onrender.com/api/health` → `200 {"status": "ok", "service": "comercio-service"}`
6. `GET https://todo-balato-comercio.onrender.com/api/health/db` → `200 {"status": "ok", "service": "comercio-service", "database": "ok"}`
7. `GET https://todo-balato-comercio.onrender.com/api/health/catalogo` → `200 {"status": "ok", "service": "comercio-service", "catalogo_interno": "ok"}` *(comprueba la comunicación privada cifrada Comercio → Catálogo con `X-Service-Token`)*
8. **Prueba negativa de seguridad:** `GET https://todo-balato-catalogo.onrender.com/api/interno/health` sin cabecera `X-Service-Token` debe responder `401` o `403`.

---

## 6. Checklist de pruebas desde el sitio publicado

Con las 4 URLs públicas arriba (y si usas el plan gratuito de Render, abriendo los `/api/health` primero para despertar los servicios):

- [ ] Abrir la URL HTTPS de Vercel y verificar el candado TLS sin alertas de contenido mixto.
- [ ] Verificar que **Inicio** cargue categorías, hasta 4 productos disponibles y textos/tema desde Gestión.
- [ ] Navegar al **Catálogo**, filtrar y abrir el **detalle** de un producto.
- [ ] Probar **registro / activación / inicio de sesión** de un cliente y verificar que se combine y guarde el carrito.
- [ ] Ejecutar una **compra de prueba** pasando por checkout y Webpay sandbox (tarjetas de prueba de Transbank) hasta el retorno y verificación de orden.
- [ ] Confirmar que al intentar llamar a un servicio desde un origen no autorizado, CORS bloquee la solicitud.

---

## 7. Operación: revisar errores, reiniciar servicios y rotar secretos

### Cómo revisar errores y logs
- **Render (Gestión, Catálogo y Comercio):** entra al servicio en el dashboard de Render → pestaña **Logs**. Todos los servicios escriben logs a consola (`StreamHandler`) sin imprimir contraseñas ni tokens. En fallos de despliegue, revisa la pestaña **Events** y los logs del último deploy.
- **Vercel (React):** entra al proyecto en Vercel → pestaña **Deployments** → selecciona el último deploy → **Building** (errores de compilación Vite) o **Runtime Logs**. En el navegador, usa DevTools (`F12` → pestañas **Console** y **Network**) para revisar errores CORS o HTTP.
- **Neon / MongoDB Atlas:** revisa el panel de monitoreo / métricas para confirmar conexiones activas y estado de la instancia.

### Cómo volver a iniciar o re-desplegar un servicio
- **Render:** abre el servicio afectado → botón **Manual Deploy** → **Deploy latest commit** (o **Clear build cache & deploy** si cambiaron dependencias en `requirements.txt`), o **Restart** desde el menú superior derecho para reiniciar solo el proceso `gunicorn`.
- **Vercel:** abre **Deployments** → menú `...` del último despliegue → **Redeploy** (obligatorio cada vez que cambies una variable `VITE_*_API_URL`, ya que Vite las inyecta al compilar).

### Cómo rotar secretos sin publicarlos
1. Genera el nuevo valor (por ejemplo `JWT_SIGNING_KEY`, `CATALOGO_SERVICIO_TOKEN`, contraseña SMTP o `DJANGO_SECRET_KEY`).
2. Actualízalo únicamente en **Environment** dentro del panel de Render en todos los servicios que lo compartan (ej. `JWT_SIGNING_KEY` en Gestión y Comercio; `CATALOGO_SERVICIO_TOKEN` en Catálogo y Comercio).
3. Guarda cambios (Render reinicia automáticamente cada servicio con el nuevo secreto). Nunca pegues el valor real en commits, README ni tickets de Jira.
