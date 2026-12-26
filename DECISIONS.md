# Decisiones arquitectónicas

## D-001: Base de datos administrativa separada

- **Estado:** Aceptada.
- **Decisión:** OManager tendrá una base PostgreSQL propia, distinta de
  todas las bases de clientes.
- **Motivo:** aislar configuración, auditoría y credenciales de los datos Odoo
  administrados.
- **Consecuencia:** ningún modelo del administrador se persistirá en bases Odoo.

## D-002: Docker solo lectura mediante Socket Proxy

- **Estado:** Aceptada para el agente; excepción del aprovisionador en D-010.
- **Decisión:** el agente accede al motor únicamente a través de Docker Socket
  Proxy con `POST=0`; solo el aprovisionador separado de D-010 recibe además
  acceso directo al socket.
- **Motivo:** una montura de socket marcada `:ro` no impide por sí sola llamadas
  API mutables; el proxy aplica el límite HTTP de solo lectura.
- **Consecuencia:** cada endpoint de lectura requerido deberá habilitarse
  explícitamente y probarse. No se permiten comandos arbitrarios.

## D-003: Primera etapa de solo lectura

- **Estado:** Aceptada.
- **Decisión:** no se modifican contenedores, redes, volúmenes, datos de
  clientes, dominios ni configuraciones preexistentes.
- **Motivo:** reconocer una infraestructura heterogénea antes de automatizarla.
- **Consecuencia:** las correcciones manuales solo afectan metadatos internos.

## D-004: Aplicaciones independientes y agente desacoplado

- **Estado:** Aceptada.
- **Decisión:** frontend, API y agente son componentes separados; la API no
  contiene lógica Docker en sus endpoints.
- **Motivo:** mantener límites de seguridad y preparar agentes en varios VPS.
- **Consecuencia:** las interfaces entre estos componentes se documentarán al
  comenzar la Fase 1.

## D-005: Alcance del Compose de Fase 0

- **Estado:** Aceptada para Fase 0; ampliada en Fase 1.
- **Decisión:** el Compose inicial levanta PostgreSQL, Redis, Socket Proxy y
  Nginx; no declara frontend, backend ni agente hasta que existan sus
  implementaciones de Fase 1.
- **Motivo:** evitar servicios ficticios, builds rotos o código funcional
  prematuro.
- **Consecuencia:** esta composición prepara infraestructura, no constituye
  aún un panel ejecutable.

## D-006: Ubicación aislada en el workspace

- **Estado:** Aceptada.
- **Decisión:** crear `omanager/` junto a los proyectos existentes, sin
  modificar sus Compose o archivos.
- **Motivo:** el directorio de trabajo contiene varios servicios independientes
  y no es una raíz Git.
- **Consecuencia:** este subdirectorio podrá inicializarse como repositorio
  independiente posteriormente si el equipo lo decide.

## D-007: HTTPS directo para el dominio del administrador

- **Estado:** Supersedida por D-008.
- **Decisión anterior:** terminar TLS en el Nginx propio con Certbot.
- **Motivo del cambio:** los puertos 80/443 pertenecen al Nginx Proxy Manager
  existente y no se interrumpirán para desplegar Manager.

## D-008: Nginx Proxy Manager como entrada TLS

- **Estado:** Aceptada.
- **Decisión:** NPM mantiene HTTPS/certificados y reenvía a Nginx de Manager por
  `172.18.0.1:82`; el Compose no publica 80 ni 443.
- **Motivo:** reutilizar el proxy activo sin cambiar sus puertos ni afectar otros
  dominios del servidor.
- **Consecuencia:** el upstream interno usa HTTP en el host bridge; el puerto
  está enlazado a la dirección gateway de la red de NPM. Revisar esa
  dirección si se recrea la red Docker. El acceso local solicitado en Fase 1
  usa `127.0.0.1:84` sin NPM; esta decisión se conserva para la alternativa
  HTTPS existente.

## D-009: Orientación a instalaciones nuevas administradas

- **Estado:** Aceptada como dirección del producto; diseño técnico pendiente.
- **Decisión:** priorizar la creación y gestión de instalaciones nuevas de
  Odoo y PostgreSQL, tanto compartidas por varias bases como aisladas por
  cliente. La importación de recursos existentes no es objetivo inicial.
- **Motivo:** el administrador debe ser el punto de creación y operación de
  sus propios recursos, sin depender de Portainer.
- **Consecuencia:** la primera interfaz será solo visual y accesible localmente.
  Las operaciones futuras de escritura entran en conflicto con D-002 y D-003:
  necesitan una propuesta y aprobación independientes antes de implementarse.
  D-008 sigue describiendo la configuración actual; se evaluará una alternativa
  independiente de Nginx Proxy Manager sin modificar el proxy existente.
- **Impacto y alternativas:** mantener solo lectura conserva el aislamiento
  actual, pero impide aprovisionar; un mecanismo de operaciones específicas y
  autorizadas permitiría crear recursos, pero incrementaría el riesgo y exige
  diseñar permisos, límites, auditoría y recuperación. Su implementación y
  tecnología quedan sin decidir.

## D-010: Aprovisionamiento de proyectos en el motor Docker existente

- **Estado:** Aceptada para una implementación inicial y local; no validada
  para producción.
- **Decisión:** OManager podrá aprovisionar proyectos nuevos con Odoo y
  PostgreSQL en el motor Docker existente mediante un aprovisionador separado,
  con el socket montado directamente y operaciones específicas. El proxy de
  descubrimiento conserva `POST=0`.
  Cada proyecto podrá utilizar repositorios públicos y privados de addons;
  para estos últimos se prevén claves de despliegue SSH de solo lectura.
- **Alcance:** publicar el acceso inicial a Odoo únicamente en un puerto local
  por proyecto. No adoptar ni modificar recursos preexistentes.
- **Motivo:** crear instalaciones desde OManager sin depender de Portainer ni
  exigir otro motor Docker.
- **Impacto y riesgos:** el aprovisionador necesitará acceso al motor Docker,
  que le confiere privilegios importantes sobre el host y los demás proyectos.
  Los nombres, etiquetas y validaciones de OManager no constituyen una barrera
  frente a un aprovisionador comprometido. Se debe diseñar autorización,
  aislamiento, auditoría, custodia de secretos, verificación SSH y recuperación
  de   fallos. La implementación inicial no incluye auditoría completa ni
  recuperación automática de despliegues interrumpidos.
- **Alternativa:** un motor Docker dedicado ofrecería mayor aislamiento a
  cambio de instalación y mantenimiento adicionales; el desarrollador eligió
  el motor existente.
- **Relación con D-002 y D-003:** se conserva el proxy de solo lectura para el
  agente actual.   La excepción de escritura se limita a este aprovisionador para recursos
  nuevos; esta decisión no autoriza comandos arbitrarios ni la modificación
  de recursos ajenos.

## D-011: Gestión de bases en despliegues administrados

- **Estado:** Aceptada para la primera implementación.
- **Decisión:** OManager podrá listar bases PostgreSQL no-template y crear
  bases Odoo en una instancia `ready` asociada a un proyecto creado por
  OManager. Las operaciones se encolan en la base administrativa y las ejecuta
  el aprovisionador de D-010 tras comprobar la propiedad de ambos contenedores.
- **Motivo:** mostrar y administrar desde el proyecto las bases de producción
  que viven dentro de su propia instancia, no las bases administrativas ni
  bases alojadas en infraestructura externa.
- **Controles:** el acceso requiere rol administrador; el nombre se valida; la
  contraseña inicial se cifra mientras espera la operación y se borra al
  completarla; la creación usa la contraseña maestra ya configurada en Odoo.
  La consulta PostgreSQL es fija y la creación se solicita por el endpoint
  estándar de gestión de bases de Odoo.
- **Límites:** no descubre ni modifica instancias externas, no permite borrar
  bases, no implementa bases de prueba ni neutralización. Una creación parcial
  se informa y no se elimina automáticamente. El acceso como usuario se
  habilitó posteriormente bajo los controles de D-012.
- **Relación con D-002, D-003 y D-010:** no cambia el proxy de solo lectura ni
  autoriza comandos arbitrarios; amplía las operaciones específicas del
  aprovisionador para recursos pertenecientes a OManager.

## D-012: Acceso SSO auditado a bases Odoo administradas

- **Estado:** Aceptada e implementada en la instancia Odoo 19 actual; el acceso
  como administrador se validó en vivo. Falta probar otros usuarios y
  escenarios negativos de ticket.
- **Decisión:** ofrecer **Conectar** como administrador y **Conectar como**
  usuario interno activo desde una base de producción de un proyecto OManager.
  Un addon `omanager_sso` en Odoo aceptará únicamente tickets HMAC firmados,
  de un solo uso y con vencimiento de 60 segundos. Cada acceso registra el
  operador OManager, la base y el ID del usuario Odoo. No se ofrece acceso a
  usuarios portal/compartidos ni al superusuario técnico de Odoo.
- **Motivo:** permitir soporte y administración desde OManager sin pedir ni
  persistir contraseñas de usuario Odoo.
- **Controles:** el secreto de firma es aleatorio por despliegue, cifrado en la
  base administrativa y montado temporalmente en Odoo; los tickets se envían
  por POST y no se guardan en la auditoría. Odoo vuelve a validar estado activo
  e interno, y consume el identificador del ticket atómicamente para impedir
  replay. La emisión requiere una sesión y rol administrador, base incluida en
  inventario reciente y protección de origen.
- **Impacto:** instalar el addon como módulo server-wide y reiniciar Odoo para
  aplicar la configuración. El desarrollador aprobó una interrupción breve;
  ya se realizó en el despliegue actual. Si la instalación falla, el acceso
  permanece deshabilitado y se ofrece reintento.
- **Límites:** usuarios Odoo locales que no sean internos activos no son
  seleccionables. La función no implementa bases de prueba, neutralización,
  acceso remoto por dominio ni recuperación de sesiones.
