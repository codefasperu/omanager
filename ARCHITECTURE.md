# Arquitectura

## Topología de Fase 1

```text
Navegador --HTTP localhost:84--> Nginx de Manager --> Frontend Next.js
                                        |
                                        +-----------> API FastAPI --> PostgreSQL administrativo

Agente local --GET only--> Docker Socket Proxy --> Docker Engine
Redis: reservado para tareas asíncronas futuras

API --operaciones persistidas--> Aprovisionador --> recursos de proyectos OManager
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

La creación inicial y la gestión de bases usan el aprovisionador separado
descrito abajo. No se habilitan comandos arbitrarios ni se administran
recursos externos.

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
manual. Todavía faltan auditoría completa y recuperación automatizada.

Las solicitudes de inventario y creación de bases se guardan como operaciones
en PostgreSQL administrativo. El aprovisionador verifica que el despliegue esté
disponible y que los IDs Docker correspondan a los roles y al proyecto antes
de ejecutar una consulta fija de inventario o solicitar la creación a Odoo.
La API nunca se conecta directamente al PostgreSQL de proyectos. Las
contraseñas iniciales se cifran en la cola y se eliminan al finalizar la
operación; los resultados contienen solo nombres de bases. La lista de usuarios
internos se cifra al persistirse temporalmente en la cola.

Según D-012, el acceso sin contraseña usa un addon Odoo dedicado y tickets
HMAC de un solo uso, con expiración de 60 segundos y registro de auditoría. La
API genera los tickets; el addon Odoo verifica la firma, la base y que el
usuario sea interno y esté activo antes de crear la sesión. El usuario
administrador se selecciona por defecto; el menú alternativo consulta usuarios
internos activos y excluye cuentas compartidas/portal. La clave aleatoria por
despliegue se cifra en PostgreSQL administrativo y se entrega a Odoo mediante
tmpfs. La instalación requiere habilitar el addon como módulo server-wide y
reiniciar Odoo. Ya se instaló en el despliegue Odoo 19 actual y se validó el
acceso real como administrador; aún falta probar en vivo la selección de otros
usuarios y los rechazos de tickets vencidos o reutilizados. Esto permite un
acceso sin contraseña controlado sin guardar sesiones o contraseñas de los
usuarios en OManager.
