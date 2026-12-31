# Cambios

## 1.1.0

- `alta_proyecto.sh` añade otro proyecto: ficha, llave, copia y una rama con la skill para planificar. El instalador también lo usa.
- La skill funciona en otra computadora sin copiar la ficha, y las instrucciones para planificar dicen los límites del capataz.
- Proyectos cuyas pruebas no son de pytest: la sección `[pruebas]` de la ficha dice cómo correrlas y el capataz lee su hoja de resultados (JUnit XML). Probado con Node 26 en un lote pequeño. `alta_node.sh` lo instala.
- Manual [De cero a tu primer lote](docs/inicio.md). Al pedir la llave, `alta_proyecto.sh` dice qué poner en cada casilla de GitHub.
- El configurador archiva y reactiva proyectos sin borrar nada.
- Oficina: anochece y amanece poco a poco. La ficha privada muestra los días («2 d 3 h») y dice «reintenta mañana» cuando toca.
- Oficina pública: Cloudflare sirve los archivos fijos sin gastar el cupo del Worker. Si ya la publicaste, los sitios que la incrustan pasan de `INCRUSTAR` a `_headers`.
- DOI de Zenodo en los README y en `CITATION.cff`.

## 1.0.3

- `CITATION.cff`, para citar el proyecto.

## 1.0.2

- Los README explican quién responde por los modelos y recomiendan los de pago para trabajo real.

## 1.0.1

- README en inglés, con sus imágenes traducidas; el español queda en `README.es.md`. La aplicación sigue en español.

## 1.0.0

Primera versión pública.

- **Capataz:** lotes con varias máquinas a la vez, compuerta de pruebas, revisión por otro modelo, respaldos automáticos, avisos y preguntas por Telegram, y continuación tras un corte.
- **Configurador:** workers, revisores, proyectos, lotes y examen de modelos gratuitos.
- **Monitor:** quién tiene la posta, historia, consumo y rendimiento por modelo.
- **Oficina:** versión privada con detalle y versión pública sin datos sensibles.
- **Demostración** con datos inventados: `python3 demo.py`.
