# Seguridad

## Reglas obligatorias

- CODEFAS Manager permanece autenticado; no debe existir acceso anónimo al panel.
- El frontend no accede al socket Docker ni directamente a bases de clientes.
- Solo el agente podrá comunicarse con el Socket Proxy.
- El proxy debe mantener `POST=0`; la montura `:ro` del socket no es por sí sola
  una barrera contra operaciones Docker mutables.
- No se aceptan comandos Docker arbitrarios desde la API o el navegador.
- No mostrar contraseñas, tokens, variables sensibles ni claves privadas.
- La autenticación usa contraseñas Argon2 y una cookie JWT `HttpOnly`,
  `Secure`, `SameSite=Strict`, limitada a `/api/auth`.
- Las solicitudes que modifican estado deben incluir el `Origin` configurado;
  no se habilita CORS para orígenes externos.
- El secreto JWT y las credenciales iniciales son obligatorios y no tienen
  valores por defecto. El administrador inicial se crea una sola vez; la
  contraseña nunca se registra ni se almacena en claro.
- Nunca guardar credenciales en texto plano; diseñar referencias a secretos y
  mínimo privilegio antes de consultar PostgreSQL de clientes.
- Evitar recopilar valores de entorno y argumentos completos si pueden contener
  secretos. La sanitización debe ocurrir antes de persistir o mostrar datos.
- No modificar recursos de clientes durante la primera etapa.

## Compose inicial

- PostgreSQL y Redis se mantienen en redes privadas.
- El Socket Proxy tiene una red dedicada y solo habilita grupos de lectura;
  `POST=0` deshabilita solicitudes HTTP de escritura.
- El socket del host solo se monta dentro del Socket Proxy.
- Las credenciales de PostgreSQL se suministran por `.env`, ignorado por Git.
  El archivo de ejemplo contiene únicamente un marcador que debe reemplazarse.
- NPM termina TLS; Nginx de Manager solo acepta tráfico en el gateway Docker
  `172.18.0.1:82`. No se publican puertos 80/443 del host desde este Compose.
- Frontend, API y PostgreSQL no publican puertos al host.
- Solo el agente comparte la red del Socket Proxy; el backend y frontend no
  montan el socket ni alcanzan el proxy.

## Operación

Antes de desplegar, configura el proxy host en NPM con upstream
`http://172.18.0.1:82` y un certificado SSL válido. No registres credenciales ni
tokens en logs. La sesión JWT dura 30 minutos; el cierre de sesión elimina la
cookie del navegador, pero no revoca un token robado antes de su expiración.
