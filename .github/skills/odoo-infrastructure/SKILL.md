---
name: odoo-infrastructure
description: Orienta el análisis de configuración, versiones, addons y relaciones de instancias Odoo Community.
---

# Infraestructura Odoo

## Cuándo usarla

Al clasificar instancias Odoo, inferir versiones o analizar su configuración y
conexión PostgreSQL.

## Procedimiento

1. Consulta `PROJECT_CONTEXT.md`, `ARCHITECTURE.md` y `docker-discovery`.
2. Determina la versión con varias evidencias disponibles; un tag de imagen no
   es prueba suficiente de la versión en ejecución.
3. Trata rutas de addons, configuración y datos de conexión como observaciones
   con fuente y confianza.
4. Relaciona Odoo con PostgreSQL solo con evidencia; marca incertidumbre como
   pendiente de verificar.
5. No muestres secretos de configuración y no inspecciones ni alteres datos de
   clientes sin alcance aprobado.

La primera etapa solo inventaría; no inicia, detiene, actualiza ni despliega Odoo.
