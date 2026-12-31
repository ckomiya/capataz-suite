# Uso

Si es tu primera vez, empieza por [De cero a tu primer lote](inicio.md). Esta página es la referencia.

Si usaste `instalar.sh`, el configurador (`http://127.0.0.1:8091`) y el monitor (`http://127.0.0.1:8090`) ya están en marcha y no hace falta arrancarlos a mano.

Las órdenes se escriben dentro de la carpeta `capataz/`. `python3 -m capataz` sin nada más muestra la ayuda completa.

## Mirar un lote de ejemplo

```
python3 -m capataz validar ejemplos/orquesta/lotes/L-004
```

Solo lee archivos. Un lote es una carpeta con `lote.md` y un archivo por tarea. La **ficha** (`ficha.toml`) dice qué proyecto, máquinas, agentes y modelos hay; las **reglas** (`reglas.toml`), cuántos intentos y cuánto tiempo se permiten.

## Un lote, de principio a fin

1. **Pide.** En tu proyecto, abre Claude Code y escribe `/capataz-planificar` y lo que quieres. La skill llega al proyecto con la rama `capataz/inicio`, que sube el instalador: fusiónala antes. Prepara el paquete, lo valida y abre un PR.
2. **Revisa el paquete** y fusiónalo. Es el mejor momento para corregir: todavía no se programó nada.
3. **Lanza** desde «Lotes», en el configurador.
4. **Mira** en el monitor o espera los avisos.
5. **Fusiona** la rama `lote-L-NNN` cuando termine. Si alguna tarea quedó escalada, ciérrala antes con Claude Code.

## Añadir otro proyecto

En la máquina del capataz:

```
sudo sh /home/capataz/capataz/scripts/pi/alta_proyecto.sh
```

Pregunta la dirección de GitHub, crea la ficha y la llave, dice dónde pegarla y sube la rama `capataz/inicio` con la skill. Fusiónala, haz `git pull` en tu computadora y abre Claude Code otra vez. Repetir el comando completa lo que falte.

## Configurador

```
python3 -m capataz web-clave     # la contraseña, una vez
python3 -m capataz web           # http://127.0.0.1:8091
```

- **Workers:** nombre, agente principal y respaldos, en orden. Cada uno atiende un lote a la vez.
- **Revisores:** un equipo común. Cada lote toma uno libre y, si puede, de un modelo distinto al que programó.
- **Proyectos:** qué workers atienden cada uno y qué revisores no pueden verlo. «Archivar proyecto» lo saca de las pantallas sin borrar nada; se recupera en «Archivados».
- **Lotes:** lanzar, detener y reanudar.
- **Modelos:** examina modelos gratuitos con tareas conocidas y sugiere dónde usarlos.

Los cambios valen desde el siguiente lote. Escucha solo en `127.0.0.1`: no lo publiques en internet.

## Monitor

En la carpeta `monitor/`:

```
python3 -m monitor --pizarras CARPETA_DE_PIZARRAS --oficina ../oficina
```

Muestra el monitor en `http://127.0.0.1:8090` y la oficina privada en `/oficina/`. Nunca escribe en las pizarras.

## Cuando se acaba el cupo

El capataz pasa al siguiente agente de la lista. Si no queda ninguno, pausa el lote y pregunta por Telegram: esperar, reintentar, elegir otro agente o parar. Sin respuesta, reintenta solo cuando se renueva el cupo. `/reanudar` lista los lotes a medias.

## Medir lo que gasta Claude Code

```
python3 -m capataz medir NOMBRE_DEL_PROYECTO
```

Suma los tokens de la última sesión de ese proyecto en esta máquina.
