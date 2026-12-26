// PERLA, la versión pública. Muestra fecha, cuántos agentes hay y, al señalar a uno, su globo. Nada más.
import { IDS, estadosDe, momento, validar } from './datos.js';
import { esNoche, textoFecha, textoHora } from './hora.js';
import { REPARTO } from './reparto.js';
import { globoPublico } from './textos.js';
import { crearVista } from './vista.js';

const $ = s => document.querySelector(s);

/** Devuelve {recibir(dato), refrescar(saltar), vista}. ahora() permite simular otra hora. */
export function crearPerla(ahora = Date.now) {
  let resumen = null;
  const vista = crearVista($('#oficina'), {
    etiquetas: () => [],
    globo: id => resumen ? globoPublico(id, resumen) : { titulo: REPARTO[id].rol, lineas: [] },
  });
  // Si dejan de llegar datos, sigue con el último resumen y la hora queda detenida en él. Sin ninguno, todos descansan.
  function refrescar(saltar = false) {
    const ms = resumen ? momento(resumen, ahora()) : null;
    vista.poner(resumen ? estadosDe(resumen, ahora()) : Object.fromEntries(IDS.map(id => [id, 'libre'])), esNoche(ms ?? ahora()), true, saltar);
    $('#cuando').textContent = ms === null ? '' : `${textoFecha(ms)}, ${textoHora(ms)}`;
  }
  $('#programadores').textContent = IDS.filter(id => REPARTO[id].rol === 'Programador').length;
  $('#qa').textContent = IDS.filter(id => REPARTO[id].rol === 'QA').length;
  refrescar(true); vista.empezar();
  setInterval(() => refrescar(), 5000);
  return {
    /** Un dato que no cumple el contrato se ignora y queda el anterior. */
    recibir(dato) { const nuevo = validar(dato), primero = !resumen; if (nuevo) { resumen = nuevo; refrescar(primero); } },
    refrescar, vista,
  };
}
