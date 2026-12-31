# capataz-suite

[English](README.md) · **Español**

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25689608.svg)](https://doi.org/10.5281/zenodo.25689608)

Un equipo de agentes de IA que programa por lotes, dirigido por un programa que no usa IA. Tú pides y apruebas; el capataz reparte, prueba, manda a revisar y avisa.

**¿Quieres usarlo?** Sigue el manual: [De cero a tu primer lote](docs/inicio.md).

<img src="docs/imagenes/oficina.png" alt="Oficina pixelada donde cada agente es un personaje: dos programan, una revisa, el capataz coordina y los demás descansan" width="760">

*La oficina, una de las cuatro partes. Los nombres, proyectos y modelos de todas las imágenes son inventados.*

## El problema y la idea

Un asistente de código potente programa bien, pero gasta su cuota en todo: planificar, escribir, probar y corregir. Otros modelos, más chicos y baratos, pueden escribir una tarea pequeña, pero fallan más y no conviene creerles cuando dicen que terminaron.

La idea es separar los papeles, como en una obra:

- El modelo más capaz **solo planifica**.
- Otros más baratos **programan** tareas pequeñas y bien descritas.
- **Otro modelo distinto revisa** cada una.
- El que dirige es un **programa común**, con reglas fijas. No se cansa, no improvisa y no gasta tokens.

## Cómo funciona

```mermaid
flowchart LR
    A[Tú pides] --> B[Claude Code<br>planifica el lote]
    B --> C{{Capataz<br>sin IA}}
    C --> D[Worker<br>programa]
    D --> E[Compuerta<br>reglas y pruebas]
    E --> F[Revisor<br>otro modelo]
    F -- rechazada --> D
    F -- aprobada --> G[Rama del lote]
    G --> H[Tú fusionas]
```

1. Escribes lo que quieres en lenguaje normal. Claude Code lo convierte en un lote de tareas con sus criterios.
2. El capataz entrega cada tarea a un *worker*, que trabaja en una carpeta aparte, sin llaves ni acceso al repositorio.
3. La compuerta comprueba sin IA que no se borraron ni debilitaron pruebas, y corre la suite encerrada y sin red.
4. Un revisor aprueba o rechaza con un motivo. Es otro modelo que el que programó, mientras el equipo tenga uno. Si rechaza, el worker lo intenta otra vez; tras dos fallos (se puede cambiar) la tarea queda escalada para ti y Claude.
5. Al terminar, el capataz sube una rama. Nada llega a la rama principal sin que tú lo fusiones.

Si un modelo se queda sin cupo o no responde, sigue su respaldo. Si no queda ninguno, el lote se pausa y te pregunta por Telegram qué hacer. Tras un corte de luz, continúa donde estaba.

## Las partes

| Carpeta | Qué es |
| --- | --- |
| [`capataz/`](capataz) | El programa que dirige: lotes, compuerta, revisión, respaldos, avisos. Incluye el **configurador** web |
| [`monitor/`](monitor) | Página de solo lectura: quién trabaja en qué, historia, tokens y rendimiento por modelo |
| [`oficina/`](oficina) | Los agentes como personajes de una oficina de 16 bits, con una versión privada y otra para publicar |

El capataz y el monitor usan solo la biblioteca estándar de Python; la oficina, solo HTML, CSS y JavaScript. No hay nada que instalar con pip ni npm para ejecutarlos.

<table>
<tr>
<td width="50%" valign="top"><b>Configurador</b>: workers, respaldos, revisores y lotes.<br><img src="docs/imagenes/configurador.png" alt="Configurador: dos workers, cada uno con su agente principal y sus respaldos"></td>
<td width="50%" valign="top"><b>Monitor</b>: quién tiene la posta en este momento.<br><img src="docs/imagenes/monitor.png" alt="Monitor: tres workers trabajando, una revisora ocupada y el avance de un lote"></td>
</tr>
</table>

## Pruébalo en un minuto

Hace falta Python 3.11 o más nuevo. No necesitas una Raspberry Pi, claves ni cuentas.

```
git clone https://github.com/ckomiya/capataz-suite
cd capataz-suite
python3 demo.py
```

En Windows, `python demo.py`. Abre las direcciones que imprime: el monitor y las dos oficinas se mueven solos con lotes inventados. **No hay modelos trabajando**: el programa escribe los mismos archivos que escribiría el capataz. El configurador no forma parte de la demostración.

## Resultados medidos

Se hizo el mismo encargo con Claude Code solo y con el capataz, y se comparó la cuota de Claude que gastó cada uno.

| Encargo | Claude solo | Con capataz | Gasto |
| --- | --- | --- | --- |
| Chico: 5 comandos | 108 233 | 110 599 | 102 %, no ahorra |
| Grande: reorganizar el código y 3 funciones | 206 674 | 129 341 | 63 %, ahorra 37 % |

En tokens ponderados: entrada + 5 × salida + 0,1 × caché leída + 1,25 × caché escrita. Los que programaron y revisaron eran modelos gratuitos. **Es una sola corrida por lado**, así que es una pista y no una prueba. Planificar cuesta casi lo mismo sea cual sea el encargo; por eso solo conviene cuando programarlo cuesta bastante más que describirlo. También es más lento: en una comparación tardó unos 25 minutos frente a 5.

## Instalación real

```
cd capataz-suite/capataz
sudo sh instalar.sh
```

El instalador comprueba el sistema y pregunta por tu proyecto antes de cambiar nada. Después crea sus propios usuarios, descarga OpenCode, genera las claves internas sin mostrarlas, instala el capataz, el configurador, el monitor y la oficina, y te dice dónde pegar en GitHub la llave del proyecto. Repetirlo actualiza y conserva claves y fichas; `sudo sh instalar.sh --comprobar` solo revisa.

**Es experimental.** Qué está probado:

| Dónde | Qué |
| --- | --- |
| Máquinas limpias con Ubuntu 24.04, x64 y ARM | Instalar desde cero, repetir la instalación, un lote con un agente simulado y reinstalar el worker, sin monitor ni oficina |
| Contenedor limpio con Ubuntu 24.04, x64 | Lo mismo, con monitor y oficina |
| La Raspberry Pi del autor, montada paso a paso | El uso diario con modelos reales |

**Sin probar:** el instalador en una Raspberry Pi limpia, y un lote con modelos reales después de instalar así. Pide permisos de administrador: léelo antes de correrlo y no lo uses en una máquina con otras cosas importantes.

Necesitas:

- Una Raspberry Pi u otra máquina con Linux de 64 bits, systemd y Python 3.11 o más nuevo, encendida mientras dure el lote.
- Claude Code para planificar.
- Un proyecto en Python con pytest, o en JavaScript con Node y sin paquetes de npm, en GitHub, con la rama principal protegida.
- Opcional: Kilo para tener más respaldos.
- Opcional: un bot de Telegram para los avisos, y Tailscale para ver el monitor desde fuera.

Tu primer lote, paso a paso: [docs/inicio.md](docs/inicio.md). Cómo se usa después: [docs/uso.md](docs/uso.md). Cómo publicar la oficina: [docs/oficina.md](docs/oficina.md). Qué escribe el capataz y lee el monitor: [monitor/docs/pizarra.md](monitor/docs/pizarra.md).

## Modelos y responsabilidad

El capataz no trae modelos ni cuentas. **Tú eliges los proveedores y tú respondes** por cumplir sus condiciones, por lo que cuestan y por el código que les envías.

- **Para trabajo real, usa modelos de pago**, o unos cuyas condiciones lo permitan con claridad. Importa sobre todo con encargos de clientes y código privado.
- **La configuración de ejemplo usa modelos gratuitos**, pensados para probar con código que no te importe compartir. Pueden guardar lo que reciben, sus cupos se agotan y cambian o desaparecen sin aviso.
- **Un respaldo debe ser de otro proveedor.** Los respaldos sirven para que el lote siga cuando un servicio falla o se acaba tu cupo. No uses varias cuentas ni varias máquinas para saltarte los límites de un mismo servicio.
- **La arquitectura se probó con modelos gratuitos**, en proyectos propios del autor. El configurador permite elegir de pago, pero están poco probados.

## Límites

- Sirve para proyectos en Python con pytest. También corre [pruebas de JavaScript con Node](docs/inicio.md#otros-lenguajes), sin paquetes de npm: por ahora se probó con un solo lote pequeño.
- Las pruebas corren sin red y sin navegador: nadie comprueba el aspecto de una página.
- El revisor también es un modelo y puede equivocarse. La última revisión es tuya.
- Es experimental y no tiene soporte ni garantías.

## Licencia y autor

Hecho por Christian Komiya, con ayuda de Claude Code. [Licencia MIT](LICENSE).

Para citarlo, usa [CITATION.cff](CITATION.cff) o su DOI en Zenodo: [10.5281/zenodo.25689608](https://doi.org/10.5281/zenodo.25689608).

El desarrollo ocurre en otro lugar y aquí se publica cada versión terminada; por eso no se reciben pull requests ni issues. Los cambios están en [CHANGELOG.md](CHANGELOG.md).
