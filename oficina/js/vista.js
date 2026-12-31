// Une el lienzo, la animación y el globo del personaje señalado. La usan todas las páginas.
import { agenteEn, aplicar, avanzar, conversa, crearOficina } from './agentes.js';
import { cieloDe, esNoche } from './hora.js';
import { ALTO, ANCHO } from './plano.js';
import { crearPintor } from './pintor.js';

/** etiquetas(): [{id, texto}]. globo(id): {titulo, lineas}. alAnimar(): tras cada cuadro. */
export function crearVista(lienzo, { etiquetas, globo, alAnimar = () => {} }) {
  const pintar = crearPintor(lienzo), oficina = crearOficina();
  const quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let senal = false, puntero = null, fijado = null, antes = null, ultimo = 0, cielo = cieloDe(Date.now());

  function dibujar(t = 1, dt = 0) {
    const id = puntero ? agenteEn(oficina, ...puntero) : fijado;
    pintar(oficina, { t, dt, etiquetas: senal ? etiquetas() : [], resaltado: id && { id, ...globo(id) }, senal, cielo });
  }
  const siQuieto = () => { if (quieto) dibujar(); };

  // con mouse basta pasar por encima; en pantallas táctiles, tocar fija el globo y tocar fuera lo quita
  function punto(e) {
    const r = lienzo.getBoundingClientRect(), b = lienzo.clientLeft;
    return [(e.clientX - r.left - b) / lienzo.clientWidth * ANCHO, (e.clientY - r.top - b) / lienzo.clientHeight * ALTO];
  }
  lienzo.addEventListener('pointermove', e => {
    if (e.pointerType !== 'mouse') return;
    puntero = punto(e); fijado = null; lienzo.style.cursor = agenteEn(oficina, ...puntero) ? 'pointer' : '';
    siQuieto();
  });
  lienzo.addEventListener('pointerleave', () => { puntero = null; siQuieto(); });
  lienzo.addEventListener('click', e => { if (!puntero) { fijado = agenteEn(oficina, ...punto(e)); siQuieto(); } });

  function medir() {
    const k = Math.max(2, Math.ceil(lienzo.clientWidth * Math.min(2, devicePixelRatio || 1) / ANCHO));
    if (lienzo.width === ANCHO * k) return;
    lienzo.width = ANCHO * k; lienzo.height = ALTO * k; dibujar();
  }
  function cuadro(ms) {
    requestAnimationFrame(cuadro);
    if (ms - ultimo < 48) return;             // unas 20 imágenes por segundo bastan para este estilo
    ultimo = ms;
    const t = ms / 1000, dt = antes === null ? 0 : Math.min(0.1, t - antes); antes = t;
    avanzar(oficina, dt); dibujar(t, dt); alAnimar();
  }

  return {
    empezar() { medir(); new ResizeObserver(medir).observe(lienzo); if (!quieto) requestAnimationFrame(cuadro); },
    /** ms: el momento que se muestra; de él salen el cielo y la hora de dormir. */
    poner(estados, ms, haySenal, saltar = false) {
      senal = haySenal; cielo = cieloDe(ms); aplicar(oficina, senal ? estados : {}, esNoche(ms), saltar || quieto); siQuieto();
    },
    /** Actividad de quien está libre: café, libro, durmiendo… */
    actividad(id) {
      const a = oficina.agentes.find(b => b.id === id);
      return a.meta?.hace === 'charla' && !conversa(oficina, a) ? 'pausa' : a.meta?.hace;
    },
    fijar(id) { fijado = id; },
    dibujar,
  };
}
