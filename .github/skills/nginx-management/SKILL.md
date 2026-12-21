---
name: nginx-management
description: Guía el inventario y análisis de Nginx sin alterar la configuración existente.
---

# Nginx

## Cuándo usarla

Al detectar Nginx/Nginx Proxy Manager o leer configuraciones accesibles para
extraer dominios, upstreams y soporte WebSocket.

## Procedimiento

1. Consulta `ARCHITECTURE.md` y `SECURITY.md`.
2. Limita la lectura a archivos accesibles explícitamente; no ejecutes contenido
   de configuración ni expongas claves privadas.
3. Conserva el origen de dominios y destinos proxy; señala ambigüedad y
   conflictos de puertos sin resolverlos automáticamente.
4. Valida análisis con configuraciones representativas y casos inválidos.
5. Mantén el Nginx de Manager aislado y sin publicar 80/443 hasta aprobación.

No edites, recargues ni reinicies Nginx existente, y no emitas certificados.
