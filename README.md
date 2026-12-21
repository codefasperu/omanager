# CODEFAS Manager

CODEFAS Manager es una plataforma para descubrir y administrar infraestructura
Odoo Community. La Fase 1 proporciona API, autenticación, interfaz inicial y un
agente de solo lectura listo para comprobar el Socket Proxy; aún no implementa
descubrimiento de inventario.

## Inicio

Si ya existe `.env`, consérvalo y añade los valores faltantes desde
`.env.example`; no lo sobrescribas. Define una contraseña inicial única para el
administrador y genera un secreto JWT con `openssl rand -hex 32`.

```sh
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Nginx Proxy Manager mantiene el HTTPS público. Configura su proxy host para
`omanager.codefasperu.com` hacia `http://172.18.0.1:82`; el backend, frontend,
PostgreSQL y el agente no publican puertos en el host. Consulta
[DEVELOPMENT.md](DEVELOPMENT.md) para detalles y [SECURITY.md](SECURITY.md)
antes de desplegar.

## Documentación del proyecto

- [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md): contexto central y estado actual.
- [ARCHITECTURE.md](ARCHITECTURE.md): componentes y límites.
- [DECISIONS.md](DECISIONS.md): decisiones arquitectónicas.
- [ROADMAP.md](ROADMAP.md): fases y estado.
- [CHANGELOG.md](CHANGELOG.md): cambios relevantes.
- [DEVELOPMENT.md](DEVELOPMENT.md): ejecución y desarrollo.
- [SECURITY.md](SECURITY.md): medidas y restricciones de seguridad.
