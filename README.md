# OManager

OManager es una plataforma para crear y administrar instalaciones
nuevas de Odoo, independiente de Portainer. La Fase 1 proporciona API,
autenticación, interfaz inicial y un agente de solo lectura. Una primera
implementación local permite desplegar proyectos nuevos con Odoo 19,
PostgreSQL 16 y addons de repositorios públicos HTTPS.
La compatibilidad con Odoo Enterprise está prevista para el futuro y todavía
no se ha implementado ni validado.

## Inicio

Para acceso local, configura `.env` a partir de `.env.example` con credenciales
únicas. Si ya existe, consérvalo y añade los valores faltantes; no lo
sobrescribas. Genera un secreto JWT con `openssl rand -hex 32`.

```sh
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Abre `http://localhost:84` en la misma máquina. El panel requiere autenticación
y permite configurar proyectos, desplegarlos y abrir Odoo en un puerto local.
Los repositorios privados, backups y la recuperación automática de fallos
aún no están disponibles. El aprovisionador tiene acceso directo al socket
Docker y privilegios importantes sobre el host; la implementación no está
validada para producción. El backend,
frontend, PostgreSQL y el agente no publican puertos en el host. Consulta
[DEVELOPMENT.md](DEVELOPMENT.md) para acceso local y la configuración opcional
existente con Nginx Proxy Manager, y [SECURITY.md](SECURITY.md) antes de desplegar.

## Documentación del proyecto

- [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md): contexto central y estado actual.
- [ARCHITECTURE.md](ARCHITECTURE.md): componentes y límites.
- [DECISIONS.md](DECISIONS.md): decisiones arquitectónicas.
- [ROADMAP.md](ROADMAP.md): fases y estado.
- [CHANGELOG.md](CHANGELOG.md): cambios relevantes.
- [DEVELOPMENT.md](DEVELOPMENT.md): ejecución y desarrollo.
- [SECURITY.md](SECURITY.md): medidas y restricciones de seguridad.
