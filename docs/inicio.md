# De cero a tu primer lote

Esta guía te lleva desde una máquina sin instalar hasta tu primer lote fusionado. Cada paso dice dónde se hace:

- **Máquina del capataz:** la Raspberry Pi o el Linux que queda encendido.
- **Tu computadora:** donde usas Claude Code. Puede ser la misma máquina.
- **GitHub:** en el navegador.

## 1. ¿Es para ti?

Sí, si tu proyecto está en Python, sus pruebas usan pytest y lo que quieres hacer se puede partir en varias tareas.

No, si:

- Sus pruebas no son de pytest y no pueden escribir una hoja de resultados JUnit XML, o necesitan un navegador. Con JavaScript sin paquetes de npm hay soporte, probado con un lote pequeño: mira [Otros lenguajes](#otros-lenguajes).
- Es un cambio chico: planificarlo cuesta casi lo mismo que hacerlo. En la única medición, un encargo chico no ahorró nada y uno grande ahorró 37 %.
- El código es privado y solo tienes modelos gratuitos: pueden guardar lo que reciben.

Si solo quieres verlo funcionando, `python3 demo.py` lo muestra con datos inventados, sin instalar nada.

## 2. Lo que necesitas

| Dónde | Qué |
| --- | --- |
| Máquina del capataz | Linux de 64 bits con systemd, Python 3.11 o más nuevo, internet y un usuario con `sudo` |
| Tu computadora | Git, Python 3.11 o más nuevo y Claude Code |
| GitHub | Un repositorio tuyo, con al menos un archivo en la rama principal |
| Opcional | Un bot de Telegram, para recibir avisos |

El instalador es experimental y pide permisos de administrador. No lo uses en una máquina con otras cosas importantes.

## 3. Instala el capataz

**En la máquina del capataz:**

```
git clone https://github.com/ckomiya/capataz-suite
cd capataz-suite/capataz
sudo sh instalar.sh
```

Si las pruebas de tu proyecto usan otros paquetes, nómbralos al final: `sudo sh instalar.sh httpx pydantic`.

Te preguntará:

1. **Nombre corto** del proyecto, por ejemplo `mi-tienda`.
2. **Dirección en GitHub**, por ejemplo `https://github.com/usuario/mi-tienda`.
3. **Rama principal.** Si es `main`, pulsa Enter.
4. **Telegram.** Si no tienes un bot, pulsa Enter.
5. **Contraseña del configurador**, de 8 caracteres o más. La eliges tú.

Casi al final muestra una llave y la dirección de GitHub donde va. **En GitHub:**

1. En «Title» escribe `capataz`.
2. En «Key» pega la línea completa, desde `ssh-ed25519`.
3. Marca «Allow write access». Sin esa casilla, el capataz no puede subir su trabajo.
4. Pulsa «Add key», vuelve a la terminal y pulsa Enter.

**Deberías ver** `INSTALACIÓN CORRECTA`. Si dice `FALTA UN PASO` o alguna línea empieza con `MAL`, mira [Si algo falla](#11-si-algo-falla). Repetir `sudo sh instalar.sh` no borra nada.

## 4. Prepara tu proyecto

**En GitHub:**

1. Abre el enlace que mostró el instalador, con la rama `capataz/inicio`. Crea el PR y fusiónalo. Trae `/capataz-planificar`, un archivo con los datos del proyecto y, si no tenías, un `CLAUDE.md` corto.
2. Protege la rama principal para que solo cambie con un PR: «Settings», «Rules», «Rulesets». En un repositorio privado puede hacer falta un plan de pago; si no puedes, sigue y no subas cambios directo a esa rama.

**En tu computadora:**

```
git clone https://github.com/usuario/mi-tienda
```

Si ya tenías la copia, entra en ella, cambia a la rama principal y haz `git pull`.

**Deberías ver** el archivo `orquesta/proyecto.toml` en la carpeta del proyecto.

## 5. Escribe qué quieres

Para un pedido corto basta el mensaje del paso 6. Para un proyecto entero, guarda un documento en el repositorio, por ejemplo `docs/requerimientos.md`:

```
# Control de inventario

## Para qué
Saber qué productos se están acabando sin revisar una hoja de cálculo.

## Qué debe hacer
- Leer los productos de un archivo CSV: código, nombre, cantidad y mínimo.
- Decir cuáles están por debajo del mínimo, del más urgente al menos urgente.
- Guardar el resultado en otro CSV.

## Qué no debe hacer
- No se conecta a internet.
- No modifica el archivo original.

## Casos especiales
- Una fila sin cantidad se informa y no se cuenta como cero.
```

Antes de seguir, revisa dos cosas:

- **De dónde salen los datos.** Si vienen de un sitio web, lee sus términos: muchos prohíben recolectarlos con programas, también para uso personal.
- **Qué paquetes externos hacen falta.** Hay que instalarlos en la máquina del capataz antes del lote (ver la tabla del final).

No escribas claves, contraseñas ni datos de clientes: los modelos van a leer ese documento.

## 6. Planifica un lote pequeño

**En tu computadora**, abre Claude Code dentro de la carpeta del proyecto. Con un pedido corto:

```
/capataz-planificar Leer el CSV de productos y listar los que están por debajo del mínimo
```

Con un documento, pide primero el plan:

```
/capataz-planificar Lee docs/requerimientos.md. Primero resume qué se va a construir y dime qué dudas o huecos ves. Luego propón los lotes, con el primero pequeño. No escribas archivos ni hagas commits hasta que yo apruebe el plan.
```

Responde sus dudas y, cuando el plan te convenza, pídele que prepare el primer lote. Que sea pequeño: sirve para comprobar que todo funciona, no para ahorrar.

**Deberías ver** un PR llamado `Paquete L-001`, o el enlace para abrirlo. Solo trae la descripción de las tareas; todavía no hay código.

## 7. Revisa y fusiona el plan

**En GitHub**, lee cada tarea del PR. Es el momento más barato para corregir:

- ¿Pide lo que quieres, y nada más?
- ¿Dice cómo se comprueba, con ejemplos de entrada y resultado?
- ¿Las «Decisiones tomadas por defecto» de la descripción te parecen bien?
- ¿Usa solo paquetes que ya instalaste?

Si algo no está bien, pídele el cambio a Claude Code en la misma sesión. Cuando esté bien, fusiónalo.

## 8. Lanza y mira

El configurador y el monitor solo se abren desde la máquina del capataz. Para verlos **en tu computadora**, abre un túnel y deja esa terminal abierta:

```
ssh -L 8090:127.0.0.1:8090 -L 8091:127.0.0.1:8091 USUARIO@MAQUINA
```

`USUARIO@MAQUINA` es lo mismo que usas para entrar por SSH. Si trabajas en la propia máquina, no necesitas el túnel.

1. Abre `http://127.0.0.1:8091` y entra con tu contraseña.
2. En «Lotes», busca `L-001`. Tarda hasta un minuto en aparecer después de fusionar.
3. Elige el worker, pulsa «Ejecutar» y luego «Confirmar».
4. Míralo en `http://127.0.0.1:8090`. Puedes cerrar todo: el lote sigue solo.

Si se acaba el cupo de los modelos, el lote se pausa y pregunta qué hacer en «Lotes» y, si lo configuraste, por Telegram.

## 9. Fusiona el resultado

Cuando termine, pulsa «Abrir el PR en GitHub» en «Lotes». La rama se llama `lote-L-001`.

**Si todas las tareas están aprobadas**, mira los cambios, pruébalos si puedes y fusiona. El revisor también es un modelo y puede equivocarse: la última revisión es tuya.

**Si alguna quedó escalada**, los modelos fallaron varias veces y le toca a Claude Code. **En tu computadora**, desde la carpeta que contiene tu proyecto:

```
git clone https://github.com/ckomiya/capataz-suite
cd capataz-suite/capataz
python3 -m capataz analista cierre --proyecto ../../mi-tienda --lote L-001
```

En Windows, `python` en lugar de `python3`. Copia el texto que muestra y pégalo en una sesión nueva de Claude Code, abierta en tu proyecto. Al terminar, revisa y fusiona la rama.

Con eso tienes tu primer lote. Haz `git pull` antes de pedir el siguiente.

## 10. Añade otro proyecto

**En la máquina del capataz:**

```
sudo sh /home/capataz/capataz/scripts/pi/alta_proyecto.sh
```

Hace las mismas preguntas y pide pegar otra llave: cada proyecto tiene la suya. **Deberías ver** `PROYECTO LISTO`. Después sigue desde el paso 4.

### Otros lenguajes

El capataz corre pytest salvo que la ficha diga otra cosa. Para un proyecto de JavaScript sin paquetes de npm, **en la máquina del capataz:**

1. Instala Node: `sudo sh /home/capataz/capataz/scripts/pi/alta_node.sh`. **Deberías ver** `NODE LISTO`.
2. Añade el proyecto con `alta_proyecto.sh`, como arriba.
3. Pega esto al final de su ficha (`/home/capataz/capataz/fichas/ficha-NOMBRE.toml`, o `ejemplos/pi/` si no tienes la carpeta `fichas`) y ajusta los patrones a tus carpetas:

```
[pruebas]
lenguaje = "node-26"
orden = ["node", "--test", "--test-reporter=spec", "--test-reporter-destination=stdout", "--test-reporter=junit", "--test-reporter-destination={hoja}"]
archivos = ["tests/*"]
protegidos = ["package.json", "package-lock.json", ".npmrc"]
```

4. Corre `alta_proyecto.sh` otra vez con la misma dirección, para que la skill también conozca el lenguaje.

Los archivos de pruebas que ya existen no se tocan: cada tarea pone las suyas en un archivo nuevo.

## 11. Si algo falla

| Lo que ves | Causa | Qué hacer |
| --- | --- | --- |
| `Unknown command: /capataz-planificar` | La skill no está en esa carpeta, o Claude Code se abrió antes de traerla | Fusiona el PR de `capataz/inicio`, haz `git pull` y abre Claude Code otra vez, dentro del proyecto |
| La skill dice que ninguna ficha coincide | Falta `orquesta/proyecto.toml` en tu copia, o usas una copia vieja del capataz | Fusiona el PR de `capataz/inicio` y haz `git pull` en el proyecto y en esa copia. Si sigue igual, corre `alta_proyecto.sh` (paso 10) |
| `FALTA UN PASO: el capataz todavía no puede leer…` | La llave no está en GitHub, o está en otro repositorio | Pégala como en el paso 3 y repite la orden que indica el mensaje |
| `FALTA UN PASO: no pude subir los archivos de inicio` | Suele ser la llave sin «Allow write access» | Bórrala en GitHub, pégala otra vez con la casilla marcada y repite la orden |
| `FALTA UN PASO: … no tiene la rama` | El repositorio está vacío o su rama tiene otro nombre | Si está vacío, crea un `README.md` en GitHub y repite la orden |
| Una línea `MAL` al instalar | Esa parte no quedó en marcha | Sigue lo que dice la línea y revisa con `sudo sh instalar.sh --comprobar` |
| «Falta la copia del proyecto» en «Lotes» | El capataz no llegó a copiarlo | Corre `alta_proyecto.sh` con la misma dirección: completa lo que falte |
| El lote no aparece en «Lotes» | El PR del paquete no está fusionado, o falta esperar | Fusiónalo, espera un minuto y recarga |
| `127.0.0.1` no abre en tu computadora | El túnel está cerrado | Ábrelo otra vez (paso 8) |
| Las pruebas no encuentran un paquete | No está en la máquina del capataz | `sudo sh /home/capataz/capataz/scripts/pi/alta_worker.sh PAQUETE`. Hazlo antes de lanzar; si una tarea ya quedó escalada por eso, ciérrala como en el paso 9 |
| Una tarea se rechaza por tocar la configuración de pytest | Esa configuración está protegida | Ponla en un PR aparte, antes del lote |
| Una prueba falla al conectarse a internet | Las pruebas corren sin red | Pide en la tarea que use respuestas simuladas |

Para el uso diario y las demás órdenes, sigue en [Uso](uso.md).
