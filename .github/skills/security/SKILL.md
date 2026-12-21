---
name: security
description: Aplica las restricciones de seguridad, secretos, autenticación y acceso Docker del proyecto.
---

# Seguridad

## Cuándo usarla

En cambios de autenticación, permisos, secretos, Docker, PostgreSQL, Nginx,
registros o exposición de datos.

## Controles

- Lee `SECURITY.md` y las decisiones aplicables en `DECISIONS.md`.
- Docker: agente como único consumidor del Socket Proxy; mantener `POST=0`,
  allowlist mínima y sin comandos arbitrarios.
- Secretos: nunca en código, UI, logs o almacenamiento en texto plano;
  sanitiza antes de persistir.
- Datos: separa la base administrativa de las bases de clientes y usa el
  privilegio mínimo.
- API/UI: autenticación y autorización explícitas, validación de entradas y
  errores sin credenciales ni información sensible.
- Operaciones: en la primera etapa solo lectura; no alterar recursos existentes.

Incluye pruebas que comprueben que el acceso mutante no está habilitado.
