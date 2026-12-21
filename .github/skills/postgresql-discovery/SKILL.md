---
name: postgresql-discovery
description: Implementa la inspección de metadatos PostgreSQL con credenciales de mínimo privilegio.
---

# Descubrimiento PostgreSQL

## Cuándo usarla

Al detectar instancias PostgreSQL, enumerar bases o leer metadatos y estadísticas.

## Procedimiento

1. Consulta `PROJECT_CONTEXT.md` y `SECURITY.md`.
2. No confundas PostgreSQL administrativo con servidores de clientes.
3. No asumas credenciales compartidas ni derives secretos de forma insegura.
4. Usa credenciales de consulta con privilegios mínimos y referencias a un
   almacén seguro; no persistas contraseñas en texto plano.
5. No expongas credenciales, DSN completos ni errores que las incluyan.
6. Registra indisponibilidad y permisos insuficientes como resultados
   verificables, sin ocultar fallos.

La inspección no debe crear, borrar, renombrar ni modificar bases o roles.
