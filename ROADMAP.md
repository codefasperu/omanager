# Roadmap

## Dirección del producto

OManager permitirá crear y administrar sus propias instalaciones Odoo,
sin depender de Portainer ni de importar instalaciones existentes.
Una instancia Odoo podrá atender varias bases que compartan versión y lógica;
otros clientes podrán tener instancias y PostgreSQL separados. El modelo no
debe asumir una sola base por instancia.

El objetivo es avanzar por etapas hacia despliegues, bases de datos, backups,
entornos de prueba, dominios y herramientas de soporte similares a las útiles
en Odoo.sh. Las capacidades futuras no están implementadas ni autorizan por sí
solas cambios en infraestructura existente.
La compatibilidad con Odoo Enterprise es un objetivo futuro y aún no está
implementada ni validada.

## Fase 0 — Cimientos

- [x] Contexto y arquitectura documentados.
- [x] Decisiones y restricciones de seguridad registradas.
- [x] Agente principal y skills iniciales de Copilot.
- [x] Compose base para PostgreSQL, Redis, Socket Proxy y Nginx.
- [x] Preparar Nginx Manager como upstream interno de Nginx Proxy Manager.
- [x] Procedimiento de ejecución documentado.

La verificación del dominio y certificado en Nginx Proxy Manager queda fuera
del primer acceso local; no es requisito para visualizar el panel.

## Fase 1 — Base y primera interfaz

- [x] Implementar backend FastAPI y su healthcheck.
- [x] Implementar frontend Next.js y su healthcheck.
- [x] Añadir migración y conexión a PostgreSQL administrativo.
- [x] Implementar agente de readiness restringido al Socket Proxy.
- [x] Añadir login inicial, sesión segura y estructura de roles.
- [x] Integrar servicios al Compose sin publicar DB, API, frontend o agente.
- [x] Añadir pruebas y validar el stack en un proyecto Compose aislado.
- [x] Sustituir la página temporal por el frontend inicial.
- [x] Preparar acceso autenticado en `http://localhost:84`, sin dominio ni
      exposición pública, y documentar su configuración.
- [x] Mostrar una interfaz inicial de proyectos, instancias y bases con estados
      vacíos claros; las opciones de creación deben estar deshabilitadas o
      identificadas como futuras, sin datos ficticios presentados como reales.
- [x] Configurar credenciales bootstrap y validar el acceso local de extremo a
      extremo sin modificar recursos de clientes.

## Fase 2 — Diseño seguro de recursos administrados

- [x] Guardar y listar borradores de proyectos con versiones y referencias de
      repositorios GitHub, sin credenciales ni operaciones de infraestructura.
- [x] Generar claves de despliegue SSH por repositorio y guardar la clave
      privada cifrada; mostrar solo la clave pública a administradores.
- [ ] Definir el modelo de proyectos, clientes, instancias Odoo y PostgreSQL,
      bases, entornos, dominios, versiones, ediciones, addons y relaciones explícitas.
- [ ] Cubrir el caso de varias bases por instancia y el de clientes aislados,
      sin imponer una relación uno a uno entre Odoo y bases.
- [ ] Diseñar permisos, almacenamiento de secretos, auditoría y operaciones
      controladas; definir alcance y propiedad de los recursos administrados.
- [ ] Completar y validar el diseño de seguridad del aprovisionador separado
      para el motor Docker existente, según D-010; conservar `POST=0` en el
      proxy actual y no permitir comandos arbitrarios. Existe una primera
      implementación local, aún sin auditoría ni recuperación completa.
- [ ] Diseñar el acceso a repositorios privados mediante claves SSH de
      despliegue de solo lectura, con custodia segura y verificación del host.
- [ ] Definir el acceso local y una alternativa independiente de Nginx Proxy
      Manager para despliegues posteriores, sin alterar el proxy existente.

## Fase 3 — Creación de instancias y bases administradas

- [ ] Crear instancias Odoo y PostgreSQL nuevas con versiones, recursos,
      almacenamiento persistente, credenciales y aislamiento definidos.
- [ ] Permitir configurar `odoo.conf` y seleccionar repositorios de addons
      públicos o privados y sus ramas para cada proyecto.
- [ ] Publicar el acceso de cada proyecto solo en un puerto local.
- [ ] Crear y listar múltiples bases dentro de una instancia administrada,
      conservando sus relaciones con Odoo y PostgreSQL. La primera versión ya
      encola el inventario y la creación para despliegues propios; el inventario
      real ya se validó en el navegador. Falta validar una creación de extremo
      a extremo antes de marcarlo.
- [ ] Habilitar acceso auditado a bases de producción como administrador o
      usuario interno activo. El addon y la UI están desplegados en el entorno
      actual, y el acceso administrador se validó en vivo. Falta probar la
      selección de otro usuario y tickets vencidos/reutilizados.
- La interfaz de proyectos muestra secciones de producción y bases de prueba;
  la lógica y neutralización de bases de prueba siguen pendientes y no se
  representan con datos ficticios.
- [ ] Mostrar estado real, errores y progreso de operaciones; definir
      recuperación ante fallos parciales y prevenir cambios fuera del alcance.
      La implementación inicial registra etapas y errores, pero la recuperación
      de despliegues interrumpidos es manual.
- [ ] Validar instalaciones compartidas y aisladas en entornos de prueba antes
      de ofrecer su uso en producción.

Se validó un despliegue aislado con Odoo 19, PostgreSQL 16 y OCA/web 19.0:
creación de una base desde Odoo y persistencia tras reiniciar ambos
contenedores. La fase sigue incompleta; faltan la gestión de múltiples bases,
backups, auditoría y recuperación de fallos. Las URL públicas HTTPS y la
organización de addons por versión amplían esta implementación inicial.

## Fase 4 — Backups y restauración

- [ ] Crear backups manuales y programados con retención y estado verificable.
- [ ] Respaldar y restaurar de forma coherente la base y su filestore; validar
      restauraciones en un entorno aislado.
- [ ] Definir almacenamiento, protección de secretos, fallos y recuperación
      antes de considerar una instalación apta para producción.

## Fase 5 — Configuración, dominios y SSL

- [ ] Gestionar configuración controlada de Odoo, incluido `odoo.conf`, con
      validación, protección de secretos y recuperación ante errores.
- [ ] Asociar dominios a bases y configurar el enrutamiento y filtro por host
      sin interferir con sitios preexistentes.
- [ ] Diseñar e implementar gestión de Nginx y certificados SSL, incluyendo
      renovación y tratamiento de conflictos.

## Fase 6 — Entornos de prueba y soporte

- [ ] Diseñar entornos de prueba aislados a partir de bases y filestores
      administrados, con protección frente a correos y otras salidas externas.
- [ ] Definir integración de repositorios, ramas, versiones y addons para
      entornos de prueba y despliegues.
- [ ] Diseñar y validar la compatibilidad con Odoo Enterprise, incluyendo
      acceso autorizado a sus componentes y requisitos de licencia.
- [ ] Evaluar acceso de soporte como usuario de una base de prueba, con
      autorización explícita, auditoría y mecanismos seguros antes de
      implementar cualquier suplantación.

## Fase 7 — Validación del MVP

- [ ] Validar de extremo a extremo creación, acceso, backups y restauración
      de instalaciones compartidas y clientes aislados.
- [ ] Verificar permisos, auditoría, aislamiento, recuperación y ausencia de
      cambios sobre recursos ajenos a Manager.
- [ ] Documentar instalación, operación, limitaciones y recuperación.

## Fuera del alcance inicial

Importar o descubrir instalaciones preexistentes no es un objetivo de estas
fases. Agentes remotos y operaciones destructivas requieren diseño y
aprobación específicos. Hasta aprobar la nueva arquitectura, el agente y el
Socket Proxy siguen siendo de solo lectura y no se crean recursos de clientes.
