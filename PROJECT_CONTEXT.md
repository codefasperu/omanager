# Contexto del proyecto

## Objetivo

Construir OManager, una plataforma interna e independiente de Portainer
para crear y administrar instalaciones nuevas de Odoo. Una instancia
Odoo podrá atender varias bases que comparten versión y lógica; también se
podrán crear instalaciones Odoo y PostgreSQL separadas para clientes aislados.
Importar o descubrir instalaciones preexistentes no es el objetivo inicial.
La compatibilidad con Odoo Enterprise se contempla a futuro y aún no está
implementada ni validada.

## Alcance actual

El panel autenticado se configura en `localhost:84`, sin dominio. Permite
guardar proyectos y referencias de repositorios en la base administrativa. El
aprovisionador crea despliegues nuevos con Odoo 19, PostgreSQL 16 y
repositorios públicos; las claves privadas aún no se usan al clonar. En esos
despliegues, administradores pueden consultar y crear bases de producción
mediante operaciones encoladas y acotadas al proyecto. El acceso SSO auditado
está desplegado en la instancia Odoo 19 actual y se validó la conexión como
administrador. Falta validar en vivo la selección de otros usuarios y los
casos de ticket vencido/reutilizado. No se descubren instancias externas.
Bases de prueba y neutralización siguen pendientes.

## Decisiones principales

- Frontend Next.js/React/TypeScript y backend Python/FastAPI serán aplicaciones
  independientes.
- La configuración de OManager residirá en PostgreSQL propio; nunca en
  las bases de datos de clientes.
- Un agente local será el único componente autorizado a consultar el Docker
  Socket Proxy. Su primera versión será de solo lectura.
- Las cuentas iniciales usan roles; la matriz de permisos y administración de
  usuarios se ampliarán antes de habilitar operaciones de infraestructura.
- Las relaciones de recursos creados por Manager deberán registrarse
  explícitamente; los recursos externos no se administrarán automáticamente.
- El acceso local usa `127.0.0.1:84`; la configuración existente con Nginx
  Proxy Manager y el upstream `172.18.0.1:82` sigue siendo opcional.
- El Docker Socket Proxy solo se conecta a la red privada del agente y conserva
  `POST=0`.
- Se aprobó un aprovisionador separado para el motor Docker existente con
  puertos locales. Su acceso al socket implica privilegios sobre el host;
  la implementación inicial y sus limitaciones constan en D-010.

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
| Aprovisionador | Python, Docker SDK y tareas en PostgreSQL administrativa | Fase 3, implementación inicial |
| Entrada pública | Nginx Proxy Manager existente | Alternativa opcional; TLS termina en NPM |
| Reverse proxy de aplicación | Nginx oficial | Compose; acceso local en `127.0.0.1:84` |

## Modelo previsto

El modelo evolucionará para incluir proyectos, clientes, servidores, agentes,
recursos Docker administrados, instancias Odoo/PostgreSQL/Nginx, bases de datos,
dominios, entornos, versiones, addons, referencias de credenciales, backups,
auditoría, usuarios y roles. Los IDs internos serán estables y se conservarán
los identificadores externos de Docker. No se presupone una relación uno a uno
entre instancias y bases de datos.

## Restricciones de la primera etapa

- No crear, eliminar, reiniciar ni modificar contenedores de clientes.
- No modificar redes, volúmenes, bases de datos, dominios ni Nginx existentes.
- No iniciar el Nginx propio mientras `npm_app` ocupe los puertos 80/443.
- No ejecutar comandos Docker recibidos desde el frontend.
- No exponer contraseñas, claves privadas ni secretos en la interfaz o logs.
- No inventar asociaciones cuando la evidencia no sea suficiente.
- La excepción para crear infraestructura nueva está documentada en D-010.

## Estructura

```text
.github/
  agents/OManagerDev.agent.md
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
