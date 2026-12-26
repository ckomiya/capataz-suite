# Formato de la pizarra

El capataz escribe una carpeta por lote dentro de `/srv/pizarras`. El nombre de la carpeta es libre: el lote y el proyecto se leen de `estado.json`. Una carpeta sin `estado.json` todavía no empezó o no es una pizarra, y se ignora.

| Archivo | Qué es | Cuándo existe |
| --- | --- | --- |
| `estado.json` | Foto actual del lote. Se reemplaza de una sola vez, así que nunca se lee a medias | Desde el inicio |
| `registro.jsonl` | Historia: un evento por línea. Solo crece; la última línea puede estar cortada | Desde el inicio |
| `cuota.json` | Lo que gastó el líder (Claude Code) | Solo si se anotó antes de lanzar |
| `actividad.json` | Lo que hace ahora el agente que tiene la posta | Mientras trabaja un agente; se borra al terminar |
| `plan.md`, `informe.md` | Texto para personas. El monitor no los necesita | Al terminar o pausar |

## Equipo configurado

En la raíz de las pizarras, junto a las carpetas, puede haber un archivo `equipo-<proyecto>.json` por proyecto: los agentes de su ficha, hoy, aunque no se haya lanzado nada.

```json
{"proyecto": "tienda-demo", "actualizado": "2026-01-15T15:00:00+00:00",
 "roles": {"worker": [{"nombre": "pi-worker", "alias": "BRUNO", "herramienta": "opencode", "version": "1.0.0",
                       "modelo": "opencode/modelo-a-free", "maquina": "pi", "sistema": "linux", "estado": "activo"}],
           "revisor": []}}
```

El orden de cada lista es el orden de preferencia. Cualquier campo de un agente puede ser `null` o faltar. `estado` distinto de `activo` significa que el capataz no lo usa.

`a_pedido: true` (solo aparece cuando lo es, aquí y en `agentes` de `estado.json`): el agente no es respaldo; solo entra si la persona lo elige, para una tarea.

`grupo` (opcional, entero desde 1; si falta, 1) separa equipos que trabajen a la vez: en cada rol, el primer agente activo de cada grupo es el principal y los siguientes son sus respaldos. Hoy el capataz no lo escribe y usa un solo grupo; el monitor ya lo admite.

## `estado.json`

| Campo | Contenido |
| --- | --- |
| `lote`, `proyecto` | Identificador y nombre. Dos proyectos pueden tener su propio L-001 |
| `pausa` | `null`, o `{"tarea", "quien", "motivo", "evento"}`; en pausas por cupo puede traer `modelo` (los agotados) y `renueva` (segundos desde 1970; el capataz reintenta 2 minutos después, o a las 6 horas si falta) |
| `parado` | `true` si la persona mandó parar el lote. Puede faltar |
| `agentes` | Lista de `{"rol", "nombre", "alias", "herramienta", "version", "modelo", "maquina", "sistema"}`. `rol` es `lider`, `worker` o `revisor`. `alias` y `modelo` pueden faltar o ser `null` |
| `agente_worker`, `agente_revisor` | `nombre` del agente en uso en cada rol (el último, si el lote ya terminó). Pueden faltar |
| `tareas` | Lista en orden de ejecución; ver abajo |

Cada tarea:

| Campo | Contenido |
| --- | --- |
| `id`, `titulo`, `depende_de` | Identificación |
| `estado` | `pendiente`, `en_curso`, `aprobada_sin_integrar`, `aprobada`, `escalada` o `bloqueada` |
| `intentos`, `fallos` | Número de intentos y el motivo de cada rechazo |
| `modelo_worker` | Último modelo que trabajó en ella, o `null` |
| `segundos_worker`, `segundos_revisor` | Suma de los intentos |
| `tokens_worker`, `tokens_revisor` | `null`, o `{"entrada", "salida", "razonamiento", "cache_lectura", "cache_escritura"}`. Cualquiera de esos campos puede faltar |

Los lotes anteriores al 22 de diciembre de 2026 no tienen `proyecto`, `agentes`, `titulo`, `depende_de` ni los tokens.

## `registro.jsonl`

Cada línea tiene `hora` (ISO 8601, UTC) y `evento`. Casi todas las de una tarea llevan también `tarea`.

| Evento | Otros campos | Qué pasó |
| --- | --- | --- |
| `lote_iniciado` | `lote`, `base` | Empezó el lote |
| `tarea_lanzada` | `intento`, `modelo` | **La posta pasa al worker** |
| `sesion_worker` | `sesion` | El worker abrió su sesión |
| `worker_termino` | `estado`, `segundos`, `modelo`, `tokens` | El worker entregó, falló o agotó el tiempo |
| `cambios_recogidos` | `archivos`, `commit` | El capataz recogió los cambios |
| `compuerta_iniciada` | `caja` (opcional) | **La posta pasa a la compuerta** (reglas y pruebas, sin IA). `caja`: las pruebas corren encerradas |
| `revisor_lanzado` | `modelo` | **La posta pasa al revisor** |
| `revision` | `decision`, `motivo`, `intentos_revisor`, `segundos`, `tokens`, `en_caja` (opcional) | Resultado: `aprobado`, `escalar`, `rechazo_compuerta`, `fallo_pruebas` o `pausa_cupo` |
| `intento_fallido` | `intento`, `motivo` | El intento no sirvió |
| `tarea_aprobada` | `commit` | La tarea entró en la rama del lote |
| `tarea_escalada` | `fallos` (número) | Agotó los intentos: queda para Claude |
| `tarea_bloqueada` | `depende_de` | Depende de una tarea que no se aprobó |
| `worker_sin_respuesta` | `modelo`, `motivo`, `nuevo_modelo` | El modelo quedó mudo y se cambió por otro |
| `revisor_sin_respuesta` | `modelo`, `motivo` | El revisor quedó mudo |
| `pausa_por_cupo`, `pausa_sesion_vieja` | `quien` | El lote se detuvo |
| `reanudado` | | Se retomó el lote |
| `intento_repetido_tras_corte` | `intento` | Hubo un corte y el intento empieza de nuevo |
| `lote_parado`, `lote_reanudado_tras_parar` | varios | La persona mandó parar o seguir desde Telegram |
| `rama_subida`, `subida_fallida` | `rama` | Subida a GitHub al terminar o pausar; llega después de `lote_terminado` |
| `lote_terminado` | `estados` | Terminó |
| `pregunta_enviada` | `pregunta`, `reenviada` | En una pausa por cupo, preguntó por Telegram qué hacer |
| `respuesta_recibida` | `pregunta`, `respuesta` (`esperar`, `otro_modelo` o `parar`), `fuente` | La persona respondió |
| `pregunta_sin_respuesta`, `pausa_espera`, `aviso_fallido` | varios | Nadie respondió; queda esperando el cupo; falló Telegram |
| `modelo_cambiado_por_decision` | `quien`, `nuevo_modelo` | Se siguió con otro modelo |
| `agente_cambiado` | `quien`, `de`, `a`, `motivo`, `tarea` | El worker o el revisor cambió de agente |

Puede haber eventos que no están en esta lista: se muestran con su nombre, sin fallar.

Un corte de luz no deja ningún evento. Si la última señal tiene muchos minutos, el lote puede estar detenido aunque `estado.json` diga `en_curso`.

## `cuota.json`

`{"lote", "anotaciones": [{"tipo", "ponderado", "sin_cache", "tokens", "modelos", "inicio", "fin", "sesiones"}]}`. `tipo` es `pedido` o `cierre`. Aquí `tokens` usa los nombres de Claude: `input_tokens`, `output_tokens`, `cache_read_input_tokens` y `cache_creation_input_tokens`. `ponderado` es una estimación.

## `actividad.json`

Un objeto con lo que hace ahora el agente que tiene la posta. El capataz lo escribe mientras trabaja un agente y lo borra al terminar; si falta, no es un objeto JSON o pesa más de 4000 bytes, el monitor lo trata como ausente. Un enlace que sale de la carpeta de la pizarra tampoco vale.

```json
{"hora": "2026-01-10T12:00:00+00:00", "tarea": "T2", "quien": "worker", "agente": "w-uno", "accion": "leyendo", "archivo": "gastos/cli.py", "pasos": 4}
```

| Campo | Contenido |
| --- | --- |
| `hora` | ISO 8601 con zona (UTC); si no se entiende queda como `null` |
| `tarea`, `quien` | Tarea y rol (`worker` o `revisor`) de la posta; si no coinciden con la posta actual, se ignora el archivo |
| `agente` | Nombre del agente que trabaja |
| `accion` | Texto no vacío con lo que está haciendo (por ejemplo `leyendo`, `editando` o `ejecutando`) |
| `archivo` | Ruta del archivo en uso, o `null` |
| `pasos` | Número entero de pasos desde 0, o `null` |

El monitor devuelve solo `accion`, `archivo`, `pasos` y `hora`; las demás claves no se copian.

## `equipos.json` (raíz de las pizarras, opcional)

Lo escribe la web de configuración del capataz (al arrancar y al guardar) y cada lanzamiento de un lote. Solo nombres,
máquina, programa y modelo: sin direcciones ni claves.

```json
{
  "workers":   [{"nombre": "UNO", "miembros": [{"maquina": "pi", "programa": "opencode", "modelo": "m/a", "modo": "solo"}]}],
  "revisores": [{"nombre": "JUEZ", "maquina": "pi", "programa": "opencode", "modelo": "m/c"}],
  "proyectos": [{"proyecto": "demo", "workers": ["UNO"], "excluidos": []}]
}
```

El primer miembro es el principal. Un lote es de un worker o revisor cuando el `alias` del agente en uso de ese rol es su
nombre. Sin este archivo, «Ahora» muestra las máquinas como antes.

## Datos de la oficina

`GET /api/oficina` devuelve los datos que usa la escena animada de la oficina:

```json
{
  "v": 1,
  "hora": "2026-01-15T15:45:00Z",
  "agentes": [
    {
      "id": "w1",
      "estado": "programando",
      "nombre": "UNO",
      "maquina": "pi",
      "modelo": "m/a",
      "proyecto": "demo",
      "lote": "L-001",
      "tarea": "T1",
      "titulo": "Guardar productos",
      "desde": "2026-01-15T15:40:00+00:00",
      "reintento": null,
      "aviso": "Seguí con T1."
    }
  ],
  "fuera": {"workers": 0, "revisores": 0},
  "aprobadas_hoy": 1
}
```

| Campo | Contenido |
| --- | --- |
| `v` | Versión del formato: `1` |
| `hora` | Hora actual en UTC con formato `AAAA-MM-DDTHH:MM:SSZ` |
| `agentes` | Workers, capataz, analista y revisores; cada uno con las claves `id`, `estado`, `nombre`, `maquina`, `modelo`, `proyecto`, `lote`, `tarea`, `titulo`, `desde`, `reintento` y `aviso`. Lo que no se sabe es `null` |
| `estado` | `programando`, `revisando`, `probando`, `coordinando`, `atendiendo`, `esperando`, `festejando`, `libre`, o `null` sin datos |
| `fuera` | Cuántos workers y revisores quedan fuera de los seis primeros |
| `aprobadas_hoy` | Tareas aprobadas hoy según el día de Lima |

Sin `equipos.json` solo aparecen `capataz` y `analista`. Si la carpeta de pizarras no existe, responde igualmente con
`aprobadas_hoy` en `0`. El endpoint admite solo `GET` y las mismas reglas de `Host` que el resto del API.
