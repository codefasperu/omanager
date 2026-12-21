# Decisiones arquitectónicas

## D-001: Base de datos administrativa separada

- **Estado:** Aceptada.
- **Decisión:** CODEFAS Manager tendrá una base PostgreSQL propia, distinta de
  todas las bases de clientes.
- **Motivo:** aislar configuración, auditoría y credenciales de los datos Odoo
  administrados.
- **Consecuencia:** ningún modelo del administrador se persistirá en bases Odoo.

## D-002: Docker solo lectura mediante Socket Proxy

- **Estado:** Aceptada.
- **Decisión:** el agente accede al motor únicamente a través de Docker Socket
  Proxy con `POST=0`; ningún otro servicio recibe el socket.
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
- **Decisión:** crear `codefas_manager/` junto a los proyectos existentes, sin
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
  está enlazado a la dirección gateway observada en `codefas_net`. Revisar esa
  dirección si se recrea la red Docker.
