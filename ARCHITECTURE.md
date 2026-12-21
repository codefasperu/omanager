# Arquitectura

## Topología objetivo

```text
Navegador --HTTPS--> Nginx Proxy Manager --HTTP :82--> Nginx de Manager
                                                       |             |
                                                       v             v
                                                Frontend Next.js  API FastAPI
                                                                      |
                                                                      v
                                                            PostgreSQL administrativo

Agente local --GET only--> Docker Socket Proxy --> Docker Engine
Redis: reservado para tareas asíncronas futuras
```

## Límites de responsabilidad

- **Frontend:** presentación, búsqueda y acciones expresamente autorizadas.
  No se conecta a Docker ni a bases de datos de clientes.
- **API:** autenticación, autorización, validación, lógica de negocio y
  persistencia de configuración. No contiene llamadas directas al Docker SDK.
- **Agente:** proceso separado, conectado únicamente a la red del Socket Proxy;
  en esta fase solo verifica disponibilidad mediante Docker SDK.
- **Socket Proxy:** expone al agente únicamente endpoints HTTP GET habilitados.
  `POST=0` es la barrera principal para bloquear operaciones de escritura.
- **PostgreSQL del administrador:** almacena configuración, estado de
  descubrimiento y auditoría; permanece en red privada y separado de los
  PostgreSQL de clientes.
- **Nginx Proxy Manager:** mantiene entrada pública y TLS para el dominio.
- **Nginx de Manager:** imagen oficial, proxy a frontend/API; publica el puerto
  80 del contenedor solo en `172.18.0.1:82` del host para el upstream NPM.

## Redes y persistencia inicial

Compose define una red privada para frontend, API y PostgreSQL, y una red
aislada para agente y Socket Proxy. El agente no publica puertos; el Socket
Proxy no comparte red con el backend o frontend. Solo Nginx publica un puerto,
ligado al gateway Docker usado por NPM. PostgreSQL y Redis usan volúmenes
persistentes. Nginx Proxy Manager gestiona certificados, renovación y HTTPS.

## Evolución

La API y el agente se ejecutan como servicios independientes. El agente aún no
envía inventario a la API; el contrato de reportes se definirá al implementar
descubrimiento. No se implementa todavía transporte remoto.

## Flujo de descubrimiento futuro

El agente obtendrá inventario de solo lectura; el backend validará y registrará
cada ejecución; la interfaz presentará estado y evidencia. La clasificación y
relaciones serán inferencias con confianza explícita y correcciones manuales
guardadas en la base interna, nunca en los recursos observados.
