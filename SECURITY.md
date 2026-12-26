# Seguridad

## Reglas obligatorias

- OManager permanece autenticado; no debe existir acceso anónimo al panel.
- El frontend no accede al socket Docker ni directamente a bases de clientes.
- Solo el agente podrá comunicarse con el Socket Proxy.
- El proxy debe mantener `POST=0`; la montura `:ro` del socket no es por sí sola
  una barrera contra operaciones Docker mutables.
- No se aceptan comandos Docker arbitrarios desde la API o el navegador.
- No mostrar contraseñas, tokens, variables sensibles ni claves privadas.
- La autenticación usa contraseñas Argon2 y una cookie JWT `HttpOnly`,
  `Secure`, `SameSite=Strict`, limitada a `/api`.
- Las solicitudes que modifican estado deben incluir el `Origin` configurado;
  no se habilita CORS para orígenes externos.
- El secreto JWT y las credenciales iniciales son obligatorios y no tienen
  valores por defecto. El administrador inicial se crea una sola vez; la
  contraseña nunca se registra ni se almacena en claro.
- Las claves privadas SSH se cifran antes de persistirse mediante una clave
  independiente `SECRETS_ENCRYPTION_KEY`. Solo se devuelve la clave pública;
  la clave maestra debe protegerse y respaldarse fuera de PostgreSQL. Quien
  acceda a ella y a los datos cifrados podrá recuperar las claves privadas.
- Nunca guardar credenciales en texto plano; diseñar referencias a secretos y
  mínimo privilegio antes de consultar PostgreSQL de clientes.
- Evitar recopilar valores de entorno y argumentos completos si pueden contener
  secretos. La sanitización debe ocurrir antes de persistir o mostrar datos.
- No modificar recursos de clientes durante la primera etapa.

## Compose inicial

- PostgreSQL y Redis se mantienen en redes privadas.
- El Socket Proxy tiene una red dedicada y solo habilita grupos de lectura;
  `POST=0` deshabilita solicitudes HTTP de escritura.
- El socket del host se monta en el Socket Proxy y en el aprovisionador
  separado de D-010. El aprovisionador tiene acceso equivalente a administrador
  del host: sus etiquetas y validaciones no son una barrera si es comprometido.
- Las credenciales de PostgreSQL se suministran por `.env`, ignorado por Git.
  El archivo de ejemplo contiene únicamente un marcador que debe reemplazarse.
- La clave maestra también se suministra por `.env`; el archivo y el acceso al
  motor Docker deben limitarse a administradores. No se debe regenerar una
  clave maestra que ya proteja datos existentes.
- La configuración local enlaza Nginx a `127.0.0.1:84`; no ofrece acceso
  remoto ni publica los puertos 80/443. En la alternativa existente con NPM,
  este termina TLS y Nginx se enlaza al gateway Docker `172.18.0.1:82`.
- Frontend, API y PostgreSQL no publican puertos al host.
- Solo el agente comparte la red del Socket Proxy; el backend y frontend no
  montan el socket ni alcanzan el proxy.
- El aprovisionador ejecuta operaciones predefinidas para proyectos nuevos,
  sin aceptar comandos, imágenes ni rutas Docker arbitrarias desde la interfaz.
  No está diseñado para gestionar recursos externos ni para producción.
- La API encola el inventario y la creación de bases solo para despliegues
  `ready`; el aprovisionador verifica los IDs y etiquetas de propiedad antes
  de contactar PostgreSQL u Odoo. El inventario usa una consulta SQL fija y
  excluye plantillas y la base `postgres`.
- La contraseña inicial de Odoo se cifra en la operación pendiente, se envía
  al contenedor mediante un archivo temporal en tmpfs y se elimina de la cola
  al completar o interrumpir el trabajo. No se devuelve ni se registra. Las
  bases parcialmente inicializadas se dejan intactas para revisión manual.
- La configuración y la contraseña PostgreSQL de cada proyecto se guardan
  cifradas. Se entregan en archivos temporales dentro de los contenedores;
  las imágenes o procesos autorizados pueden leerlos en tiempo de ejecución.
  Protege el socket, la clave maestra y la base administrativa.
- Los repositorios públicos pueden ejecutar código dentro de Odoo: usa solo
  fuentes y módulos en los que confíes. El acceso a repositorios privados
  todavía no está habilitado para despliegues.
- Las URL de clonación admiten solo HTTPS, sin credenciales ni parámetros.
  Cada destino se resuelve antes de clonar y debe contener solo direcciones
  públicas; un proxy local limita las conexiones Git a dichas direcciones y al
  servidor indicado. No se siguen redirecciones ni se clonan submódulos.
- Los errores pueden dejar recursos parciales que requieren revisión manual;
  no se eliminan automáticamente volúmenes ni datos.
- El acceso SSO sigue D-012: tickets firmados HMAC, expiración de 60 segundos,
  un solo uso y auditoría de operador, base y UID Odoo. Nunca persistir el
  ticket completo ni registrar su contenido. La lista de usuarios internos se
  cifra en la cola administrativa; solo usuarios activos no compartidos se
  pueden seleccionar. El addon valida estas condiciones de nuevo en Odoo.
- El secreto SSO es aleatorio por despliegue, cifrado con
  `SECRETS_ENCRYPTION_KEY` en la base administrativa y entregado a Odoo en
  `/run/omanager/sso-secret` mediante tmpfs. Protege la clave maestra y el
  aprovisionador: quien controle el socket Docker o el secreto de cifrado puede
  suplantar el flujo de confianza de OManager.

## Operación

El acceso HTTP local está limitado a `localhost` y mantiene la cookie `Secure`.
Para acceso remoto se necesita HTTPS; la configuración opcional con NPM requiere
un certificado válido. No registres credenciales ni tokens en logs. La sesión
JWT dura 30 minutos; el cierre de sesión elimina la cookie del navegador, pero
no revoca un token robado antes de su expiración.
