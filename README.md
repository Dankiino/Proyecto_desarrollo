# Todo Balato

Aplicación web de comercio electrónico compuesta por un frontend en React y tres microservicios Django independientes:

- **Frontend React:** [`todo_balato_react/`](./todo_balato_react/README.md) (Vite + React)
- **Servicios Django:** [`todo_balato_services/`](./todo_balato_services/README.md) (`gestion-service`, `catalogo-service` y `comercio-service`)
- **Guía de publicación y operación segura (DEA-56):** [`DESPLIEGUE.md`](./DESPLIEGUE.md) (Vercel + Render + Neon + MongoDB Atlas)

Para ejecutar en local, revisa el `README.md` de cada carpeta y configura cada `.env` local a partir de su `.env.example` (sin subir secretos al repositorio).
