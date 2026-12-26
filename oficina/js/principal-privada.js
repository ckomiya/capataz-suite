import { IDS } from './datos.js';
import { esNoche, textoFecha, textoHora } from './hora.js';
import { REPARTO } from './reparto.js';
import { leerPrivado, lineasDe, nombreDe } from './privado.js';
import { tituloDe } from './textos.js';
import { crearVista } from './vista.js';

const CADA_MS = 5000, SIN_RESPUESTA_MS = 30000;
const $ = s => document.querySelector(s);
let datos = null, ultima = -Infinity, siempre = true, primera = true;

const haySenal = () => datos !== null && performance.now() - ultima < SIN_RESPUESTA_MS;
const presentes = () => IDS.filter(id => datos?.agentes[id]);
const lineas = id => lineasDe(datos.agentes[id], vista.actividad(id), Date.now());

const vista = crearVista($('#oficina'), {
  etiquetas: () => siempre ? presentes().filter(id => !['libre', null].includes(datos.agentes[id].estado)).map(id => {
    const a = datos.agentes[id]; return { id, texto: [nombreDe(a), a.proyecto, a.tarea].filter(Boolean).join(' · ') };
  }) : [],
  globo(id) {
    const l = lineas(id);
    return { titulo: tituloDe(id, datos.agentes[id].nombre), lineas: [l.hace, l.tarea, l.tiempo, l.equipo].filter(Boolean) };
  },
  alAnimar: fichas,
});

function poner(nodo, valor) { if (nodo.textContent !== (valor ?? '')) nodo.textContent = valor ?? ''; nodo.hidden = !valor; }
const CAMPOS = ['hace', 'tarea', 'tiempo', 'aviso', 'equipo'];

function fichas() {
  const lista = $('#lista'), ids = haySenal() ? presentes() : [];
  if (lista.dataset.ids !== ids.join()) {
    lista.dataset.ids = ids.join();
    lista.replaceChildren(...ids.map(id => {
      const li = document.createElement('li'), b = document.createElement('b'), rol = document.createElement('i');
      li.id = `ficha-${id}`; b.style.setProperty('--c', REPARTO[id].ropa); rol.textContent = REPARTO[id].rol;
      li.append(b, ' ', rol, ...CAMPOS.map(c => { const s = document.createElement('span'); s.className = c; return s; }));
      return li;
    }));
  }
  for (const id of ids) {
    const li = document.getElementById(`ficha-${id}`), l = lineas(id), nombre = nombreDe(datos.agentes[id]);
    poner(li.querySelector('b'), nombre); li.querySelector('i').hidden = nombre.toLowerCase() === REPARTO[id].rol.toLowerCase();
    for (const c of CAMPOS) poner(li.querySelector(`.${c}`), l[c]);
  }
}

function mostrar() {
  const ahora = Date.now(), senal = haySenal(), ids = presentes(), cuantos = r => senal ? ids.filter(id => id[0] === r && id.length === 2).length : 'sin datos';
  vista.poner(Object.fromEntries(ids.map(id => [id, datos.agentes[id].estado])), esNoche(ahora), senal, primera && senal);
  if (senal) primera = false;
  $('#fecha').textContent = textoFecha(ahora); $('#reloj').textContent = textoHora(ahora);
  $('#programadores').textContent = cuantos('w'); $('#qa').textContent = cuantos('r');
  $('#aprobadas').textContent = senal ? datos.aprobadas ?? 'sin datos' : 'sin datos';
  poner($('#fuera'), senal && datos.fuera ? `Hay ${datos.fuera} agentes más que no caben en la sala.` : null);
  poner($('#error'), senal ? null : 'El monitor no responde. La página lo vuelve a intentar cada 5 segundos.');
  fichas();
}

async function consultar() {
  try {
    const r = await fetch('/api/oficina', { cache: 'no-store', signal: AbortSignal.timeout(CADA_MS * 2) });
    const nuevo = r.ok ? leerPrivado(await r.json()) : null;
    if (nuevo) { datos = nuevo; ultima = performance.now(); }
  } catch { /* sin respuesta: haySenal lo refleja */ }
  mostrar();
  setTimeout(consultar, CADA_MS);
}

$('#siempre').addEventListener('click', e => { siempre = !siempre; e.currentTarget.setAttribute('aria-pressed', siempre); vista.dibujar(); });
vista.empezar(); consultar();
