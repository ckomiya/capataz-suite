// Pinta la oficina en un lienzo chico y lo agranda sin suavizar.
import { ALTO, ANCHO, DESCANSOS, ESCRITORIOS, LIBRERO, VENTANAS, anchoMesa, asiento, cama } from './plano.js';
import { conversa, enSuLugar, trabaja } from './agentes.js';
import { REPARTO } from './reparto.js';
import { TINTA, claro, lienzo, mezcla, oscuro, pincel } from './pincel.js';
import { personaje } from './personajes.js';
import * as M from './muebles.js';

const IDS = Object.keys(ESCRITORIOS);
const LUZ_ENCENDIDA = 0.35;                  // parte de la oscuridad de la noche que se nota con la luz prendida
const TONO_MESA = id => id === 'capataz' ? '#59637c' : id === 'analista' ? '#4f6a5a' : id[0] === 'r' ? '#7d5a86' : '#9c6238';
const TONO_SILLA = id => id === 'capataz' ? '#d9a21b' : id === 'analista' ? '#3f8f86' : id[0] === 'r' ? '#8a5fc4' : '#c2453b';

function pintarFondo(q) {
  for (let j = 56; j < ALTO; j += 8) {
    for (let i = 0; i <= ANCHO; i += 32) {
      const k = (j / 8 % 2) * 16;
      q(i + k - 16, j, 32, 8, ['#c08a58', '#b98250', '#c79262'][(i / 32 + j / 8) % 3]); q(i + k - 16, j, 1, 8, '#a06c40');
    }
    q(0, j, ANCHO, 1, '#a97546');
  }
  q(0, 0, ANCHO, 56, '#e9dcc4'); q(0, 0, ANCHO, 4, '#6b4a38'); q(0, 44, ANCHO, 12, '#a8704a'); q(0, 44, ANCHO, 1, '#d29a6c'); q(0, 55, ANCHO, 2, '#5a3a2a');
  for (let i = 0; i < ANCHO; i += 20) q(i, 46, 1, 9, '#8c5a3a');
  const alfombra = (x, y, w, h, c) => {
    q(x, y, w, h, oscuro(c, 0.35)); q(x + 2, y + 2, w - 4, h - 4, c); q(x + 5, y + 5, w - 10, h - 10, claro(c, 0.25)); q(x + 7, y + 7, w - 14, h - 14, c);
  };
  alfombra(8, 94, 148, 34, '#b8483f'); alfombra(246, 94, 148, 34, '#6a55a8'); alfombra(84, 196, 104, 48, '#2f7f86');
  q(172, 8, 56, 34, TINTA); q(174, 10, 52, 30, '#22304a');
  M.librero(q, ...LIBRERO);
  // dormitorio, con la puerta abajo a la izquierda
  q(226, 200, 174, 64, '#8391bd'); for (let i = 228; i < ANCHO; i += 16) q(i, 200, 1, 64, '#7583b0');
  q(222, 186, 178, 14, '#e9dcc4'); q(222, 196, 178, 6, '#a8704a'); q(222, 186, 178, 2, '#6b4a38'); q(222, 186, 4, 52, '#6b4a38');
}

/** El color del sol bajo: crece hasta la mitad del cambio y luego lo tapa la noche. */
const ocaso = oscuridad => 1 - Math.abs(oscuridad * 2 - 1);

/** oscuridad va de 0 (día) a 1 (noche); en medio pasa por el naranja del amanecer o del atardecer. */
function pintarCielo(x, t, oscuridad, manana) {
  const q = pincel(x), alto = 42, noche = Math.max(0, oscuridad * 2 - 1), calido = Math.min(1, oscuridad * 2);
  x.save(); x.beginPath(); for (const v of VENTANAS) x.rect(...v); x.clip();
  const franja = cs => cs.forEach((c, i) => q(0, i * alto / 3, ANCHO, alto / 3 + 1, c));
  franja(['#4fb0ee', '#7cc8f4', '#b4e2f8']);
  if (calido > 0) {
    x.globalAlpha = calido; franja(['#6a5aa8', '#e8798a', '#ffb765']);
    // el sol baja por la derecha al atardecer y sube por la izquierda al amanecer
    x.fillStyle = '#ffe9a0'; x.beginPath(); x.arc(manana ? 32 : 368, 14 + oscuridad * 32, 6, 0, 7); x.fill();
    x.globalAlpha = 1;
  }
  for (let i = 0; i < 8; i++) {
    const u = (i * 67 + t * 2) % (ANCHO + 30) - 24, v = 10 + (i * 13) % 14;
    const c = mezcla('#ffffff', '#ffc4b0', calido); q(u, v + 2, 18, 4, c); q(u + 4, v, 9, 3, c);
  }
  if (noche > 0) {
    x.globalAlpha = noche; franja(['#0b1038', '#141b52', '#1f2a6b']);
    x.globalAlpha = Math.max(0, noche * 2 - 1); // las estrellas y la luna, con el cielo ya casi oscuro
    for (let i = 0; i < 80; i++) if ((i + Math.floor(t * 1.5)) % 7) q((i * 73) % ANCHO, 8 + (i * 41) % 24, 1, 1, '#fff6c8');
    x.fillStyle = '#fff2b0'; x.beginPath(); x.arc(272, 18, 7, 0, 7); x.fill();
    x.fillStyle = '#0f1546'; x.beginPath(); x.arc(276, 16, 6, 0, 7); x.fill();
    x.globalAlpha = 1;
  }
  for (let i = 0; i < ANCHO; i += 6) {
    const z = 5 + (i * 7) % 11 * 0.5; q(i, 40 - z, 6, z, mezcla('#79a889', '#2a2f63', oscuridad));
    if (oscuridad > 0.6 && i % 4 === 0) q(i + 2, 42 - z, 1, 1, '#ffd76a');
  }
  x.restore();
  for (const [a, b, w, h] of VENTANAS) {
    q(a - 2, b - 2, w + 4, 2, '#6b4a38'); q(a - 2, b + h, w + 4, 2, '#6b4a38'); q(a - 2, b, 2, h, '#6b4a38'); q(a + w, b, 2, h, '#6b4a38');
    q(a + w / 2 - 1, b, 2, h, '#6b4a38'); q(a - 3, b + h + 2, w + 6, 2, '#d29a6c');
  }
}

function pintarAgente(x, a, t) {
  const quieto = enSuLugar(a), q = pincel(x), n = IDS.indexOf(a.id);
  if (quieto && a.meta.pose === 'cama') return;
  let pose = quieto ? a.meta.pose : a.hacia, cuadro = quieto ? 0 : Math.floor(t * 6) % 2, sube = 0;
  const gira = pose === 'der';
  if (gira) pose = 'side';
  if (pose === 'sentado') { sube = 7; if (a.meta.hace !== 'esperando') cuadro = Math.floor(t * 5 + n) % 2; }
  else if (pose === 'sofa') sube = 3;
  else q(a.x - 6, a.y - 2, 12, 3, 'rgba(30,20,50,.28)');
  if (quieto && a.meta.hace === 'festejando') sube = Math.round(Math.abs(Math.sin(t * 6 + n)) * 6);
  x.save(); x.translate(Math.round(a.x), Math.round(a.y) - 36 - sube); if (gira) x.scale(-1, 1);
  x.drawImage(personaje(a.id, pose, cuadro), -13, 0); x.restore();
  if (!quieto) return;
  const { hace } = a.meta, y = a.y - sube;
  if (hace === 'cafe') { q(a.x - 9, y - 11, 4, 4, '#fff'); if (t % 1 < 0.5) q(a.x - 8, y - 14, 1, 2, '#fff'); }
  if (hace === 'libro') { q(a.x - 5, y - 9, 10, 5, '#2f74d0'); q(a.x - 4, y - 9, 8, 3, '#fff'); }
  if (hace === 'regar') { q(a.x - 12, y - 11, 5, 4, '#4f8fc0'); q(a.x - 14, y - 12, 2, 1, '#4f8fc0'); if (t % 1 < 0.7) q(a.x - 15, y - 10 + Math.floor(t * 8) % 5, 1, 2, '#9fdcff'); }
  if (hace === 'festejando') for (let i = 0; i < 9; i++)
    q(a.x - 14 + (i * 11) % 29, y - 44 + (Math.floor(t * 14) + i * 7) % 34, 2, 1, ['#ffd23f', '#6df0a0', '#ff5c7a', '#7cc8ff'][i % 4]);
}

function globo(q, x, y) { q(x - 7, y - 10, 15, 11, TINTA); q(x - 6, y - 9, 13, 9, '#fff'); q(x - 1, y + 1, 3, 1, TINTA); }

function pintarGlobo(q, oficina, a, t) {
  if (!enSuLugar(a)) return;
  const { hace } = a.meta, n = IDS.indexOf(a.id);
  if (hace === 'durmiendo') {
    const [u, v] = cama(a.id), s = Math.floor(t * 1.5 + n) % 2;
    for (const [z, c, d] of [[5, 6, -4], [4, 11, -10]]) {
      q(u + c, v + d - s, z, 1, '#fff'); q(u + c, v + d - s + z - 1, z, 1, '#fff');
      for (let i = 1; i < z - 1; i++) q(u + c + z - 1 - i, v + d - s + i, 1, 1, '#fff');
    }
  }
  if (hace === 'charla' && conversa(oficina, a) && (Math.floor(t / 2) + n) % 2) {
    globo(q, a.x, a.y - 35); for (let i = 0; i < 3; i++) q(a.x - 4 + i * 3, a.y - 40 - (Math.floor(t * 4) % 3 === i), 2, 2, TINTA);
  }
  if (hace === 'esperando') {
    const x = a.x + 14, y = a.y - 38;
    globo(q, x, y); q(x - 3, y - 8, 7, 7, '#e0a030'); q(x - 2, y - 7, 5, 5, '#fff8e0'); q(x, y - 7, 1, 3, TINTA);
    if (Math.floor(t) % 2) q(x, y - 5, 3, 1, TINTA); else q(x, y - 5, 1, 2, TINTA);
  }
}

export function crearPintor(destino) {
  const fondo = lienzo(ANCHO, ALTO), chico = lienzo(ANCHO, ALTO), sombra = lienzo(ANCHO, ALTO);
  pintarFondo(pincel(fondo.getContext('2d')));
  const x = chico.getContext('2d'), q = pincel(x), y = sombra.getContext('2d');
  let oscuridad = null, penumbra = null;

  function oscurecer(fuerza, presentes) {
    y.globalCompositeOperation = 'source-over'; y.clearRect(0, 0, ANCHO, ALTO);
    y.fillStyle = `rgba(14,16,66,${0.6 * fuerza})`; y.fillRect(0, 0, ANCHO, ALTO);
    y.globalCompositeOperation = 'destination-out'; y.fillStyle = '#000'; for (const v of VENTANAS) y.fillRect(...v);
    const luces = presentes.filter(trabaja).map(a => asiento(a.id));
    for (const [a, b] of luces) {
      const g = y.createRadialGradient(a, b - 24, 2, a, b - 24, 48); g.addColorStop(0, '#000'); g.addColorStop(1, 'rgba(0,0,0,0)');
      y.fillStyle = g; y.fillRect(a - 48, b - 72, 96, 96);
    }
    x.drawImage(sombra, 0, 0);
    x.globalCompositeOperation = 'lighter';
    for (const [a, b] of luces) {
      const g = x.createRadialGradient(a, b - 28, 1, a, b - 28, 40); g.addColorStop(0, `rgba(255,190,90,${0.26 * fuerza})`); g.addColorStop(1, 'rgba(255,170,60,0)');
      x.fillStyle = g; x.fillRect(a - 40, b - 68, 80, 80);
    }
    x.globalCompositeOperation = 'source-over';
  }

  /** etiquetas: [{id, texto}] o vacío. resaltado: {id, titulo, lineas} del personaje señalado. senal: false apaga la oficina. */
  return function pintar(oficina, { t, dt = 0, etiquetas = [], resaltado = null, senal = true, cielo }) {
    const hacia = (v, meta) => v === null || dt === 0 ? meta : v + Math.sign(meta - v) * Math.min(Math.abs(meta - v), dt / 1.5);
    oscuridad = hacia(oscuridad, cielo.oscuro);
    // mientras estén despiertos, la luz de la sala sigue encendida
    penumbra = hacia(penumbra, cielo.oscuro * (oficina.noche ? 1 : LUZ_ENCENDIDA));
    const presentes = senal ? oficina.agentes.filter(a => a.presente) : [];
    const porId = Object.fromEntries(presentes.map(a => [a.id, a]));
    x.drawImage(fondo, 0, 0); pintarCielo(x, t, oscuridad, cielo.manana);
    // cada cosa con la altura de su base: lo de más abajo tapa a lo de más arriba
    const cosas = [
      ...IDS.flatMap(id => {
        const [a, b] = ESCRITORIOS[id], [u, v] = asiento(id);
        return [[b + 20, () => M.mesa(q, a, b, anchoMesa(id), TONO_MESA(id))], [v + 1, () => M.silla(q, u, v, TONO_SILLA(id))]];
      }),
      ...IDS.map(id => [236, () => M.cama(q, ...cama(id), id, !!porId[id] && enSuLugar(porId[id]) && porId[id].meta.pose === 'cama')]),
      [184, () => { M.cafetera(q, 14, 162, t); M.cafetera(q, 46, 162, t + 1); }], [180, () => M.maquinita(q, 84, 152, t)],
      [142, () => M.planta(q, 2, 124)], [106, () => { M.planta(q, 157, 88); M.planta(q, 230, 88); }], [226, () => M.planta(q, 204, 208)],
      [221, () => M.sofa(q, 106, 205, 56, '#e0a030')],
      [236, () => { q(60, 220, 24, 12, '#9c6238'); q(60, 230, 24, 3, '#5a3524'); q(66, 222, 8, 5, '#fff'); q(77, 223, 3, 3, '#e2323f'); }],
      ...presentes.map(a => [a.y, () => pintarAgente(x, a, t)]),
    ];
    cosas.sort((a, b) => a[0] - b[0]).forEach(c => c[1]());
    if (penumbra > 0 || !senal) oscurecer(senal ? penumbra : 1.25, presentes);
    if (senal && ocaso(oscuridad) > 0) { x.fillStyle = `rgba(255,130,60,${0.12 * ocaso(oscuridad)})`; x.fillRect(0, 42, ANCHO, ALTO - 42); }
    IDS.forEach((id, n) => {
      const a = porId[id], [u, v] = ESCRITORIOS[id];
      M.pantalla(q, u + anchoMesa(id) / 2 - 8, v - 4, t, n, a && trabaja(a) ? a.meta.hace : null);
      // tablero de la pared: un cuadro por agente
      const c = !a ? '#3a4a6a' : trabaja(a) ? (a.estado === 'esperando' ? '#e0a030' : '#6df0a0') : a.meta.hace === 'durmiendo' ? '#6a78c8' : '#cfe3f2';
      q(178 + n % 4 * 12, 13 + (n >> 2) * 13, 9, 9, c); q(180 + n % 4 * 12, 15 + (n >> 2) * 13, 5, 2, oscuro(c, 0.5));
    });
    for (const a of presentes) pintarGlobo(q, oficina, a, t);

    const o = destino.getContext('2d'), k = destino.width / ANCHO;
    o.imageSmoothingEnabled = false; o.drawImage(chico, 0, 0, destino.width, destino.height);
    const letra = Math.max(10 * destino.width / (destino.clientWidth || destino.width), k * 6.4);
    o.textAlign = 'center'; o.textBaseline = 'middle';
    if (!senal) {
      o.font = `700 ${k * 16}px "Pixelify Sans", ui-monospace, monospace`; o.fillStyle = '#fff'; o.fillText('Sin señal', destino.width / 2, destino.height * 0.47);
      return;
    }
    o.font = `700 ${letra}px system-ui, sans-serif`;
    const puestas = [];
    for (const { id, texto } of etiquetas) {
      const a = porId[id]; if (!a || !texto || !enSuLugar(a)) continue;
      const enCama = a.meta.pose === 'cama', w = o.measureText(texto).width + letra, h = letra * 1.5;
      const cx = Math.max(w / 2 + 2, Math.min(destino.width - w / 2 - 2, a.x * k)), y0 = (enCama ? 240 : a.y + 4) * k + h / 2;
      let cy = y0;
      // si choca con otra etiqueta, baja una fila
      while (puestas.some(p => Math.abs(p.cx - cx) < (p.w + w) / 2 + 2 && Math.abs(p.cy - cy) < h)) cy += h * 1.06;
      if (cy + h / 2 > destino.height) cy = y0 - h * 1.06;
      puestas.push({ cx, cy, w });
      o.fillStyle = '#fff'; o.fillRect(cx - w / 2, cy - h / 2, w, h); o.fillStyle = REPARTO[id].ropa; o.fillRect(cx - w / 2, cy - h / 2, Math.max(3, k), h);
      o.fillStyle = TINTA; o.fillText(texto, cx + k / 2, cy + 1);
    }
    const a = resaltado && porId[resaltado.id];
    if (a) {
      const g = letra * 1.15, borde = k * 2, fuente = n => `${n} ${g}px system-ui, sans-serif`, limite = destino.width - borde * 2 - g * 1.4;
      const cabe = v => { if (o.measureText(v).width <= limite) return v; while (v && o.measureText(`${v}…`).width > limite) v = v.slice(0, -1); return `${v}…`; };
      o.font = fuente(700); const titulo = cabe(resaltado.titulo), anchos = [o.measureText(titulo).width];
      o.font = fuente(400); const lineas = resaltado.lineas.map(cabe); anchos.push(...lineas.map(v => o.measureText(v).width));
      const w = Math.max(...anchos) + g * 1.4, h = g * (2 + 1.3 * lineas.length), enCama = enSuLugar(a) && a.meta.pose === 'cama';
      const px = (enCama ? cama(a.id)[0] + 8 : a.x) * k, punta = (enCama ? cama(a.id)[1] : a.y - 39) * k;
      const cx = Math.max(w / 2 + borde, Math.min(destino.width - w / 2 - borde, px)), y0 = Math.max(borde, punta - h - k * 3);
      o.fillStyle = TINTA; o.fillRect(cx - w / 2 - k, y0 - k, w + k * 2, h + k * 2); o.fillRect(px - k * 2, y0 + h, k * 4, k * 3);
      o.fillStyle = '#fff'; o.fillRect(cx - w / 2, y0, w, h); o.fillRect(px - k, y0 + h, k * 2, k * 2);
      o.fillStyle = REPARTO[a.id].ropa; o.fillRect(cx - w / 2, y0, w, Math.max(2, k));
      o.fillStyle = TINTA; o.font = fuente(700); o.fillText(titulo, cx, y0 + g * 1.15);
      o.font = fuente(400); lineas.forEach((v, i) => o.fillText(v, cx, y0 + g * (2.45 + 1.3 * i)));
    }
  };
}
