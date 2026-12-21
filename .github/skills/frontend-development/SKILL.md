---
name: frontend-development
description: Define las convenciones para la futura interfaz Next.js, TypeScript y shadcn/ui de CODEFAS Manager.
---

# Desarrollo frontend

## Cuándo usarla

Al iniciar o modificar el panel web y sus componentes visuales.

## Reglas

- Consulta `PROJECT_CONTEXT.md`, `ARCHITECTURE.md` y `SECURITY.md`.
- Usa Next.js, React, TypeScript, Tailwind CSS y shadcn/ui.
- Consume exclusivamente la API autenticada; nunca conectes el navegador a
  Docker, PostgreSQL ni servicios internos.
- Representa estados de carga, error, vacío e incertidumbre con claridad.
- Sanitiza el contenido dinámico y no renderices secretos, claves ni variables
  sensibles.
- Mantén el diseño responsive, accesible y sobrio; añade pruebas para
  comportamiento y estados relevantes.

No implementes acciones de escritura de infraestructura en la primera etapa.
