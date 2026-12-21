# Arquitectura

## Topología de Fase 1

```text
Navegador --HTTP localhost:84--> Nginx de Manager --> Frontend Next.js
                                        |
                                        +-----------> API FastAPI --> PostgreSQL administrativo

Agente local --GET only--> Docker Socket Proxy --> Docker Engine
Redis: reservado para tareas asíncronas futuras
```

La configuración anterior con Nginx Proxy Manager y HTTPS permanece disponible
como alternativa; no es necesaria para el acceso local.

## Límites de responsabilidad

- **Frontend:** presentación, búsqueda y acciones expresamente autorizadas.
  No se conecta a Docker ni a bases de datos de clientes.
- **API:** autenticación, autorización, validación, lógica de negocio y
  persistencia de configuración. No contiene llamadas directas al Docker SDK.
- **Agente:** proceso separado, conectado únicamente a la red del Socket Proxy;
  en esta fase solo verifica disponibilidad mediante Docker SDK.
- **Socket Proxy:** expone al agente únicamente endpoints HTTP GET habilitados.
  `POST=0` es la barrera principal para bloquear operaciones de escritura.
- **PostgreSQL del administrador:** almacena los usuarios y, en el futuro,
  la configuración y auditoría; almacena claves privadas SSH cifradas y
  permanece en red privada y separado de los PostgreSQL de clientes.
- **Nginx Proxy Manager:** alternativa existente para entrada pública y TLS.
- **Nginx de Manager:** imagen oficial, proxy a frontend/API; la configuración
  local publica el puerto 80 del contenedor solo en `127.0.0.1:84`.

## Redes y persistencia inicial

Compose define una red privada para frontend, API y PostgreSQL, y una red
aislada para agente y Socket Proxy. El agente no publica puertos; el Socket
Proxy no comparte red con el backend o frontend. Solo Nginx publica un puerto,
ligado a loopback en la configuración local. PostgreSQL y Redis usan volúmenes
persistentes. En la alternativa con NPM, este gestiona certificados y HTTPS.

## Evolución prevista

La prioridad es crear y administrar instalaciones nuevas, no descubrir o
importar las existentes. Manager deberá registrar explícitamente las
relaciones entre sus instancias Odoo, PostgreSQL, bases, dominios y entornos,
incluyendo varias bases por instancia y clientes aislados.

El acceso local autenticado no depende de Nginx Proxy Manager. La alternativa
independiente para acceso remoto seguro está pendiente. La API y el agente
continúan separados; el agente no ejecuta operaciones de creación ni existe
transporte remoto.

La creación inicial usa el aprovisionador separado descrito abajo. No se
habilitan comandos arbitrarios ni se administran recursos existentes.

## Aprovisionamiento inicial

Según D-010, el aprovisionador separado consume trabajos persistidos por la
API y accede directamente al motor Docker; el proxy de descubrimiento sigue en
solo lectura. Crea para cada proyecto una red, tres volúmenes y contenedores
Odoo 19 y PostgreSQL 16, y publica Odoo únicamente en un puerto loopback.
Clona repositorios públicos HTTPS sin submódulos ni credenciales. Un proxy
local limita cada clonación al servidor solicitado y a direcciones públicas
resueltas antes de conectarse. Los repositorios nuevos se guardan bajo
`public/<versión>/<propietario>/<repositorio>` dentro del volumen de addons;
se conserva la estructura anterior de los despliegues existentes. Odoo no
busca addons recursivamente: OManager configura internamente las rutas de
cada repositorio y su carpeta padre. Los identificadores de recursos se
registran en la base administrativa; los fallos se informan sin borrar datos.

El acceso al motor confiere privilegios importantes sobre el host y no queda
aislado por etiquetas o nombres. La configuración y contraseña se cifran en
la base y se entregan a los contenedores mediante archivos en tmpfs. El
aprovisionador los vuelve a suministrar tras reinicios. Se ejecuta una sola
instancia del aprovisionador; la recuperación de trabajos interrumpidos es
manual. Todavía faltan auditoría completa, recuperación automatizada,
repositorios privados y validación para producción.
