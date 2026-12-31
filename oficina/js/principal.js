// Demostración de PERLA con datos inventados y mandos para cambiar la situación y la hora.
import { SITUACIONES, resumenDe } from './demo.js';
import { horaLocal } from './hora.js';
import { crearPerla } from './perla.js';

const elegido = { situacion: 'trabajo', hora: 'actual' };
const HORAS = { amanecer: 5.9, dia: 10.5, atardecer: 18.5, noche: 23.5 };

function ahora() {
  const ms = Date.now(), h = HORAS[elegido.hora];
  if (h === undefined) return ms;
  const local = horaLocal(ms);
  return ms + ((h - local.h) * 60 - local.m) * 60e3;
}

const perla = crearPerla(ahora);
function actualizar(saltar = false) { perla.recibir(resumenDe(elegido.situacion, ahora())); if (saltar) perla.refrescar(true); }
function marcar() { document.querySelectorAll('button[data-grupo]').forEach(b => b.setAttribute('aria-pressed', elegido[b.dataset.grupo] === b.dataset.valor)); }

document.querySelector('#situaciones').replaceChildren(...Object.entries(SITUACIONES).map(([k, s]) => {
  const b = document.createElement('button'); b.type = 'button'; b.dataset.grupo = 'situacion'; b.dataset.valor = k; b.textContent = s.nombre; return b;
}));
document.addEventListener('click', e => {
  const b = e.target.closest('button[data-grupo]'); if (!b) return;
  elegido[b.dataset.grupo] = b.dataset.valor; marcar(); actualizar();
});

marcar(); actualizar(true);
setInterval(() => actualizar(), 30000);
// para revisar cuadros sueltos sin esperar a la animación
window.__oficina = { elegir(o, t = 2, id = null) { Object.assign(elegido, o); perla.vista.fijar(id); marcar(); actualizar(true); perla.vista.dibujar(t); } };
