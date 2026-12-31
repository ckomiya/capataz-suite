# La oficina

Hay dos versiones, y nunca comparten datos.

| | Pública (`perla.html`) | Privada (`privada.html`) |
| --- | --- | --- |
| Lee | `estado.json`, un resumen de lista cerrada | `/api/oficina` del monitor |
| Al señalar a un agente | Nombre, puesto, programa y un proyecto ficticio | Además modelo, máquina, lote, tarea y tiempo |
| Si se corta la señal | Sigue con el último resumen y la hora detenida | Se apaga y lo dice |

`index.html` es la pública con datos inventados y mandos de prueba. `js/ajustes.js` guarda el desfase horario de la oficina: con `-5`, los agentes duermen de 22:00 a 6:00 en UTC-5. El cielo oscurece de 18:00 a 19:00 y aclara de 5:30 a 6:30.

## Publicarla en Cloudflare

El capataz envía el resumen a un Worker de Cloudflare (`worker/index.js`), que lo valida otra vez, lo guarda y lo entrega en `/estado.json`. La página y sus archivos los sirve Cloudflare directamente, sin gastar el cupo diario del Worker. El resumen no admite texto libre: solo palabras de una lista, números con límite y el nombre del agente.

1. Cambia `oficina.example.com` en `wrangler.jsonc` por tu dominio y `www.example.com` en `_headers` por la web que la va a incrustar. Publica la carpeta `oficina/` con `npx wrangler deploy`.
2. Genera una clave con `python3 -c "import secrets; print(secrets.token_hex(32))"` y guárdala en el Worker como secreto `CLAVE_ENVIO`.
3. En la máquina del capataz, corre `capataz/scripts/pi/alta_perla.sh https://TU_DOMINIO` y pega la misma clave.
4. Opcional, en Cloudflare: activa «Always Use HTTPS» y añade una regla de *Rate limiting* para las rutas `/estado.json` y `/estado`, con 5 peticiones en 10 segundos por IP. Vale para todos los subdominios, así que no la apliques a todas las rutas.

Los sitios que pueden incrustarla están en `frame-ancestors`, en `_headers`.
