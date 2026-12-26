# Desarrollo y ejecución

## Requisitos

- Docker Engine y Docker Compose v2.
- Puerto 84 disponible en la interfaz local.

## Configuración inicial

El proyecto ya puede tener un `.env` local con credenciales. **No lo
sobrescribas.** Añade los valores que falten tomando como referencia
`.env.example`:

- `JWT_SECRET`: genera uno con `openssl rand -hex 32`.
- `SECRETS_ENCRYPTION_KEY`: clave independiente de Fernet, necesaria para
  proteger las claves privadas de repositorios. Genérala una sola vez con
  `python3 -c 'import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())'`
  y colócala en `.env` sin compartirla. No la cambies ni la regeneres: las
  claves privadas existentes dejarían de poder descifrarse. Conserva una
  copia segura separada de la base administrativa.
- `BOOTSTRAP_ADMIN_EMAIL`: correo inicial del superadministrador.
- `BOOTSTRAP_ADMIN_PASSWORD`: contraseña única de al menos 14 caracteres.
- Para acceso local: `PUBLIC_ORIGIN=http://localhost:84`,
  `MANAGER_PROXY_BIND_IP=127.0.0.1`, `MANAGER_HTTP_PORT=84` y
  `COOKIE_SECURE=true`. Usa exactamente `localhost`, no `127.0.0.1`, en el
  navegador: la protección de origen compara la dirección completa.

El usuario inicial se crea solo si la tabla de usuarios está vacía. Cambiar
estas variables después no restablece ni cambia contraseñas existentes.
Protege `.env` con permisos restrictivos y no compartas sus credenciales. La
cookie sigue marcada `Secure`; los navegadores modernos permiten esta cookie
en `http://localhost`. No uses HTTP para acceso remoto.

## Nginx Proxy Manager opcional

La configuración anterior con NPM sigue siendo una alternativa para HTTPS y no
es necesaria para acceso local. Requiere una red y un NPM ya existentes. Para
usarla, configura `PUBLIC_ORIGIN` con el dominio HTTPS que elijas,
`MANAGER_PROXY_BIND_IP=172.18.0.1` y `MANAGER_HTTP_PORT=82`, y en NPM crea o
actualiza el Proxy Host:

- **Domain:** el dominio configurado en `PUBLIC_ORIGIN`.
- **Scheme:** `http`
- **Forward Hostname/IP:** `172.18.0.1`
- **Forward Port:** `82`
- Activa WebSocket Support.
- Selecciona o emite el certificado SSL en NPM y fuerza HTTPS.

El proxy upstream está enlazado solo a la dirección gateway de la red de NPM,
para que el servicio no publique HTTP en las interfaces públicas del host. Si
se recrea esa red, obtiene el gateway con:

```sh
docker network inspect --format '{{(index .IPAM.Config 0).Gateway}}' NOMBRE_DE_RED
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
`healthy`. Comprueba el acceso local desde el host:

```sh
curl http://localhost:84/api/health/ready
```

Entra en `http://localhost:84` con las credenciales bootstrap. El backend aplica
Alembic y crea el superadministrador inicial al arrancar. El agente únicamente
comprueba que puede llegar al Docker Socket Proxy. Los administradores pueden
guardar borradores con versiones y URL HTTPS de repositorios públicos, por
ejemplo `https://github.com/OCA/web.git` o una URL pública de GitLab. También
siguen admitidas las referencias antiguas `propietario/repositorio` de GitHub.
Al elegir **Crear instancia**, indica un puerto local libre, una contraseña
maestra de Odoo y el contenido de `odoo.conf` con una única sección `[options]`.
No incluyas contraseñas en la configuración; OManager establece las opciones
de conexión, rutas de addons y puerto. Guarda la contraseña maestra de forma
segura. El despliegue clona repositorios públicos y crea recursos nuevos.
El estado y el acceso a `http://localhost:PUERTO` aparecen en el proyecto.
Dentro de un proyecto con instancia disponible, **Producción** lista las bases
no-template de su PostgreSQL administrado y permite solicitar la creación de
una base Odoo nueva con correo y contraseña inicial. Las operaciones se
procesan en segundo plano; la contraseña se cifra en la cola y se elimina al
terminar. No se crean bases en servicios externos. Una creación que falle
después de crear la base puede requerir revisión manual y no se elimina
automáticamente. No se implementan aún bases de prueba ni neutralización. El
acceso SSO permite entrar como administrador o elegir un
usuario interno activo sin pedir su contraseña. Los tickets son firmados,
expiran en 60 segundos, son de un solo uso y generan una auditoría. La lista
de usuarios se cifra mientras permanece en la cola administrativa. El addon
está desplegado en la instancia actual y el acceso administrador se validó en
el navegador; falta validar la selección de otro usuario y rechazos de tickets
vencidos/reutilizados.
La lista está disponible en `/projects`; cada proyecto usa su identificador
UUID en `/projects/{id}`, con producción en esa ruta y bases de prueba en
`/projects/{id}/testing`. Las rutas también verifican la sesión autenticada.

Solo están admitidos Odoo 19.0, PostgreSQL 16 y repositorios públicos HTTPS,
sin credenciales, parámetros, redirecciones ni submódulos. Los servidores deben
resolver a direcciones públicas. Los repositorios nuevos se guardan en el
volumen de addons como `public/19.0/propietario/repositorio`, incluyendo su
directorio `.git` y el historial de la rama elegida; para grupos anidados se
conservan los niveles adicionales.
Las carpetas se derivan de la URL en minúsculas y dos repositorios no pueden
tener la misma ruta ni rutas anidadas, incluso si pertenecen a servidores
distintos. OManager genera `addons_path` internamente, incluyendo la carpeta
del repositorio y su padre; no hace falta escribirlo en `odoo.conf`. Los
despliegues anteriores mantienen sus rutas originales. El límite conjunto es
de 300 MiB y 40 000 archivos, incluido `.git`; cada clonación tiene un tiempo
máximo de 180 segundos y no se admiten enlaces simbólicos en los repositorios.

No hay reintento, borrado ni limpieza automática de despliegues
fallidos: pueden quedar contenedores, redes y volúmenes parciales. Revisa
sus identificadores antes de cualquier intervención manual. No es apto aún
para producción ni incluye backups; el aprovisionador necesita el socket de
Docker y sus privilegios equivalen a administración del host. No ejecutes
varias réplicas del aprovisionador.

La interfaz simplificada no muestra la pantalla de claves para repositorios
privados. La generación de claves existente aún no comprueba autorizaciones ni
se utiliza para clonar; los repositorios privados no están habilitados para
despliegues.

La sesión ahora se limita a `/api` para autenticar las rutas de proyectos. Si
una sesión anterior solo puede acceder a `/api/auth`, cierra sesión y vuelve
a iniciar sesión.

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
