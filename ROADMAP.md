# Roadmap

## Fase 0 — Cimientos

- [x] Contexto y arquitectura documentados.
- [x] Decisiones y restricciones de seguridad registradas.
- [x] Agente principal y skills iniciales de Copilot.
- [x] Compose base para PostgreSQL, Redis, Socket Proxy y Nginx.
- [x] Preparar Nginx Manager como upstream interno de Nginx Proxy Manager.
- [ ] Verificar el Proxy Host y el certificado SSL en NPM.
- [x] Procedimiento de ejecución documentado.

## Fase 1 — Infraestructura básica

- [x] Implementar backend FastAPI y su healthcheck.
- [x] Implementar frontend Next.js y su healthcheck.
- [x] Añadir migración y conexión a PostgreSQL administrativo.
- [x] Implementar agente de readiness restringido al Socket Proxy.
- [x] Añadir login inicial, sesión segura y estructura de roles.
- [x] Integrar servicios al Compose sin publicar DB, API, frontend o agente.
- [x] Añadir pruebas y validar el stack en un proyecto Compose aislado.
- [x] Sustituir la página temporal por el frontend inicial.
- [ ] Configurar credenciales bootstrap en `.env` y desplegar el proyecto principal.
- [ ] Verificar el Proxy Host y certificado SSL en Nginx Proxy Manager.

## Fase 2 — Descubrimiento Docker

- [ ] Descubrir contenedores, imágenes, redes, volúmenes y métricas permitidas.
- [ ] Registrar estado, logs y ejecuciones con errores explícitos.

## Fase 3 — Clasificación y relaciones

- [ ] Clasificar Odoo, PostgreSQL, Nginx, Redis y otros con confianza.
- [ ] Detectar versiones y relaciones sin inventar asociaciones.
- [ ] Permitir correcciones manuales almacenadas solo internamente.

## Fase 4 — Descubrimiento PostgreSQL

- [ ] Añadir credenciales de mínimo privilegio y almacenamiento seguro.
- [ ] Enumerar bases y metadatos con tratamiento explícito de fallos.

## Fase 5 — Descubrimiento Nginx

- [ ] Leer configuraciones accesibles de forma segura.
- [ ] Extraer dominios, destinos, WebSocket y conflictos sin modificarlos.

## Fase 6 — Interfaz de descubrimiento

- [ ] Integrar dashboard y vistas de servidores, contenedores y servicios.
- [ ] Añadir filtros, estados vacíos, errores y paginación.

## Fase 7 — Validación del MVP

- [ ] Validar instalaciones limpias y escenarios heterogéneos.
- [ ] Verificar aislamiento, permisos de solo lectura y ausencia de cambios
  sobre recursos de clientes.

## Fuera de alcance hasta aprobación posterior

Crear o eliminar bases de clientes, backups/restauraciones, despliegues,
administración de Nginx/certificados, cambios en contenedores y agentes remotos.
