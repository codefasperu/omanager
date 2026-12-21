# Changelog

Los cambios se registran en orden cronológico inverso.

## Sin versión — 2026-12-16

- Creada la base documental y las instrucciones iniciales de Copilot.
- Preparado Compose de Fase 0 con servicios privados de infraestructura.
- Añadidos backend FastAPI, frontend Next.js, autenticación inicial y agente
  local restringido al Socket Proxy.
- Integrado Nginx de Manager detrás del Nginx Proxy Manager existente.
- Probado el login/cierre de sesión y healthchecks en un Compose aislado; el
  despliegue principal espera configuración de credenciales en `.env`.
