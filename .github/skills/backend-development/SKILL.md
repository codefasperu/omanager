---
name: backend-development
description: Define la separación de responsabilidades para FastAPI, servicios, repositorios, esquemas y modelos.
---

# Desarrollo backend

## Cuándo usarla

Al implementar la API FastAPI, persistencia, autenticación o lógica de negocio.

## Reglas

- Consulta `ARCHITECTURE.md`, `DECISIONS.md` y `SECURITY.md`.
- Separa endpoints REST, esquemas Pydantic, servicios, repositorios e
  integraciones.
- No coloques lógica Docker directamente en rutas HTTP; el agente recopila
  observaciones y la API valida/persiste datos.
- Usa Alembic para cambios de esquema y PostgreSQL exclusivo del administrador.
- Valida entradas, aplica autorización y devuelve errores explícitos sin filtrar
  secretos ni detalles internos.
- Añade pruebas unitarias/integración apropiadas y documenta nuevas decisiones.

El backend nunca acepta comandos Docker arbitrarios ni permite acceso anónimo.
