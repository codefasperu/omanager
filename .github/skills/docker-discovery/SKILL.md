---
name: docker-discovery
description: Guía el inventario Docker estrictamente de solo lectura a través del Docker Socket Proxy.
---

# Descubrimiento Docker

## Cuándo usarla

Al implementar lectura de contenedores, imágenes, redes, volúmenes, eventos o
estadísticas Docker.

## Procedimiento

1. Consulta `ARCHITECTURE.md` y `SECURITY.md`.
2. Usa el cliente del agente contra el Socket Proxy; nunca montes el socket en
   el backend ni en el frontend.
3. Habilita solo el grupo de proxy requerido. Mantén `POST=0`.
4. Conserva IDs Docker y servidor de origen; no uses nombres como identidad.
5. Sanitiza variables de entorno y argumentos antes de persistirlos o mostrarlos.
6. Representa fallos/inaccesibilidad explícitamente y cubre el comportamiento
   con pruebas usando respuestas controladas.

No implementar creación, ejecución, reinicio, eliminación o modificación de
recursos en esta skill ni aceptar rutas/comandos API arbitrarios del usuario.
