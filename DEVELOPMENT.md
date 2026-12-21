# Desarrollo y ejecución

## Requisitos

- Docker Engine y Docker Compose v2.
- Red Docker externa `codefas_net`, compartida con `npm_app`.
- Puertos 80/443 conservados por Nginx Proxy Manager.

## Configuración inicial

El proyecto ya puede tener un `.env` local con credenciales. **No lo
sobrescribas.** Añade los valores que falten tomando como referencia
`.env.example`:

- `JWT_SECRET`: genera uno con `openssl rand -hex 32`.
- `BOOTSTRAP_ADMIN_EMAIL`: correo inicial del superadministrador.
- `BOOTSTRAP_ADMIN_PASSWORD`: contraseña única de al menos 14 caracteres.
- `MANAGER_PROXY_BIND_IP`: gateway actual de `codefas_net` (`172.18.0.1`).

El usuario inicial se crea solo si la tabla de usuarios está vacía. Cambiar
estas variables después no restablece ni cambia contraseñas existentes.

## Nginx Proxy Manager

En NPM crea o actualiza el Proxy Host:

- **Domain:** `omanager.codefasperu.com`
- **Scheme:** `http`
- **Forward Hostname/IP:** `172.18.0.1`
- **Forward Port:** `82`
- Activa WebSocket Support.
- Selecciona o emite el certificado SSL en NPM y fuerza HTTPS.

El proxy upstream está enlazado solo a la dirección gateway de `codefas_net`,
para que el servicio no publique HTTP en las interfaces públicas del host. Si
se recrea esa red, obtiene el gateway con:

```sh
docker network inspect --format '{{(index .IPAM.Config 0).Gateway}}' codefas_net
```

Actualiza `MANAGER_PROXY_BIND_IP` si el resultado ya no es `172.18.0.1`.
Nginx Proxy Manager no se modifica desde este proyecto.

## Iniciar y comprobar

```sh
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail=100
```

Espera a que PostgreSQL, backend, frontend, agente y Nginx aparezcan como
`healthy`. Comprueba el proxy desde el host:

```sh
curl -H 'Host: omanager.codefasperu.com' http://172.18.0.1:82/api/health/ready
curl -I https://omanager.codefasperu.com
```

El backend aplica Alembic y crea el superadministrador inicial al arrancar.
El agente únicamente comprueba que puede llegar al Docker Socket Proxy; el
descubrimiento de inventario se implementará en la Fase 2.

## Pruebas

Las pruebas unitarias del backend pueden ejecutarse en un contenedor Python:

```sh
docker run --rm -v "$PWD/backend:/app" -w /app python:3.13-slim \
  sh -ec 'pip install --no-cache-dir ".[test]" && pytest'
```

Las pruebas del agente usan el mismo patrón con `./agent`. El build de Compose
valida la compilación de frontend y los Dockerfiles de las tres aplicaciones.

## Detener

```sh
docker compose down
```

Esto conserva los volúmenes de PostgreSQL y Redis. `docker compose down -v`
elimina permanentemente los datos del administrador; no lo uses como limpieza
rutinaria.

## Convenciones

- Mantener frontend, API y agente separados.
- Añadir pruebas para cada comportamiento nuevo.
- No habilitar métodos mutables en el Socket Proxy ni montar su socket en API o UI.
- Documentar cambios arquitectónicos en `DECISIONS.md`.
- No presentar inventario ficticio como infraestructura real.
