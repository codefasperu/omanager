---
name: testing
description: Selecciona pruebas y verificaciones para cambios incrementales de CODEFAS Manager.
---

# Pruebas

## Cuándo usarla

En cualquier cambio de comportamiento, integración, configuración o seguridad.

## Procedimiento

1. Consulta `DEVELOPMENT.md` y la documentación de la fase activa.
2. Añade pruebas enfocadas que fallen sin el cambio y cubran el caso límite
   relevante.
3. Para descubrimiento, usa fixtures controlados; nunca dependas de una
   infraestructura real de clientes para pruebas rutinarias.
4. Verifica los límites de solo lectura y la sanitización de secretos.
5. Valida Compose/configuraciones y ejecuta el test runner existente más pequeño
   que cubra el cambio.
6. Informa fallos y verificaciones omitidas explícitamente.

No crees pruebas con datos ficticios que se presenten como inventario real.
