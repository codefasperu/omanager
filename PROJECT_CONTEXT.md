# Contexto del proyecto

## Objetivo

Construir CODEFAS Manager, una plataforma interna para inventariar y, en fases
posteriores, administrar infraestructura Docker que aloja Odoo Community.
Debe reconocer recursos preexistentes y externos sin asumir que todos siguen
una misma convención ni modificar recursos de clientes durante la primera etapa.

## Alcance actual

La Fase 1 incluye FastAPI, Next.js, PostgreSQL administrativo, migraciones,
login inicial, agente local con conexión de solo lectura al Socket Proxy y
Nginx interno detrás del Nginx Proxy Manager existente. No implementa
descubrimiento de contenedores, bases de datos clientes ni cambios de
infraestructura.

## Decisiones principales

- Frontend Next.js/React/TypeScript y backend Python/FastAPI serán aplicaciones
  independientes.
- La configuración de CODEFAS Manager residirá en PostgreSQL propio; nunca en
  las bases de datos de clientes.
- Un agente local será el único componente autorizado a consultar el Docker
  Socket Proxy. Su primera versión será de solo lectura.
- Las cuentas iniciales usan roles; la matriz de permisos y administración de
  usuarios se ampliarán antes de habilitar operaciones de infraestructura.
- Las asociaciones inferidas entre recursos deben conservar evidencia y nivel
  de confianza; las asociaciones inciertas se marcarán como pendientes.
- Los recursos externos no se considerarán administrados automáticamente.
- Nginx Proxy Manager termina HTTPS; Nginx de Manager se limita al upstream
  HTTP `172.18.0.1:82`, enlazado a la interfaz gateway de `codefas_net`.
- El Docker Socket Proxy solo se conecta a la red privada del agente y conserva
  `POST=0`.

Las decisiones y sus motivos se registran en [DECISIONS.md](DECISIONS.md).

## Componentes previstos

| Componente | Tecnología prevista | Estado |
|---|---|---|
| Panel web | Next.js, React, TypeScript, Tailwind CSS | Fase 1 |
| API | FastAPI, Pydantic, SQLAlchemy, Alembic | Fase 1 |
| Base interna | PostgreSQL independiente | Compose |
| Cola futura | Redis | Compose; aún no consumido |
| Límite de acceso Docker | Docker Socket Proxy, solo lectura | Compose |
| Agente local | Python, Docker SDK; health/readiness solamente | Fase 1 |
| Entrada pública | Nginx Proxy Manager existente | TLS termina en NPM |
| Reverse proxy de aplicación | Nginx oficial, upstream interno | Compose |

## Modelo previsto

El modelo evolucionará para incluir clientes, servidores, agentes, recursos
Docker, instancias Odoo/PostgreSQL/Nginx, bases de datos, dominios, entornos,
relaciones de infraestructura, referencias de credenciales, ejecuciones de
descubrimiento, auditoría, usuarios y roles. Los IDs internos serán estables y
se conservarán los identificadores externos de Docker. No se presupone una
relación uno a uno entre instancias y bases de datos.

## Restricciones de la primera etapa

- No crear, eliminar, reiniciar ni modificar contenedores de clientes.
- No modificar redes, volúmenes, bases de datos, dominios ni Nginx existentes.
- No iniciar el Nginx propio mientras `npm_app` ocupe los puertos 80/443.
- No ejecutar comandos Docker recibidos desde el frontend.
- No exponer contraseñas, claves privadas ni secretos en la interfaz o logs.
- No inventar asociaciones cuando la evidencia no sea suficiente.
- Toda capacidad nueva de escritura debe esperar a una etapa posterior y una
  decisión de seguridad documentada.

## Estructura

```text
.github/
  agents/codefas-manager.agent.md
  skills/<skill>/SKILL.md
backend/
frontend/
agent/
infra/nginx/
  nginx.conf
  templates/
docker-compose.yml
```

Las carpetas de aplicación mantienen sus respectivos Dockerfiles y pruebas.
