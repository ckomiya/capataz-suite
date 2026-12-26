import { FEMENINO, REPARTO } from './reparto.js';
import { TINTA, claro, oscuro } from './pincel.js';

export function mesa(q, x, y, w, tono) {
  q(x, y + 6, w, 10, tono); q(x, y + 14, w, 5, oscuro(tono, 0.35)); q(x, y + 6, w, 1, claro(tono));
  q(x + 1, y + 19, 2, 3, oscuro(tono, 0.5)); q(x + w - 3, y + 19, 2, 3, oscuro(tono, 0.5));
  const m = x + w / 2;
  q(m - 9, y - 5, 18, 14, TINTA); q(m - 8, y - 4, 16, 11, '#26304a'); q(m - 2, y + 9, 4, 2, TINTA);
  q(m - 6, y + 11, 12, 2, '#e8e4d8');
  q(x + 2, y + 8, 4, 4, '#fff'); q(x + 3, y + 9, 2, 2, '#7b4a2a');
  q(x + w - 7, y + 8, 6, 5, '#f3efe0'); q(x + w - 6, y + 9, 4, 1, '#8a94b0');
}

/** Lo que muestra la pantalla según el trabajo. (x, y): esquina de una pantalla de 16 x 11. */
export function pantalla(q, x, y, t, n, hace) {
  if (!hace) { q(x + 3, y + 4, 1, 1, '#53d08a'); return; }
  const base = { esperando: '#3a3048', atendiendo: '#4a1c2c' }[hace] ?? '#10324a';
  q(x, y, 16, 11, base);
  if (hace === 'programando')
    for (let r = 0; r < 4; r++)
      q(x + 1 + r % 3, y + 1 + r * 2.5, 3 + ((r * 5 + n * 3 + Math.floor(t * 4)) * 7) % 10, 1, ['#6df0a0', '#ffd76a', '#7cc8ff', '#ff8fa3'][(r + n) % 4]);
  if (hace === 'revisando') {
    const k = Math.floor(t * 1.2) % 4;
    for (let r = 0; r < 3; r++) { q(x + 2, y + 2 + r * 3, 2, 2, r < k ? '#6df0a0' : '#5d7896'); q(x + 6, y + 2 + r * 3, 8 - r % 2 * 2, 1, '#cfe3f2'); }
  }
  if (hace === 'probando') {
    q(x + 2, y + 2, 12, 1, '#ffd76a'); q(x + 2, y + 5, 12, 3, '#2a5470'); q(x + 2, y + 5, Math.floor(t * 5) % 13, 3, '#6df0a0');
  }
  if (hace === 'coordinando') {
    const k = Math.floor(t * 1.5) % 6;
    for (let i = 0; i < 6; i++) q(x + 1 + i % 3 * 5, y + 1 + (i > 2 ? 5 : 0), 4, 4, i === k ? '#ffd76a' : '#4f86a8');
  }
  if (hace === 'atendiendo') { q(x + 7, y + 2, 2, 4, '#ffd23f'); if (t % 1 < 0.6) q(x + 7, y + 8, 2, 2, '#ffd23f'); }
  if (hace === 'esperando') q(x + 5 + Math.floor(t * 2) % 3 * 2, y + 5, 2, 1, '#b9a8d0');
}

/** Silla de oficina vista por detrás. (x, y): el punto del asiento. */
export function silla(q, x, y, tono) {
  q(x - 7, y - 2, 14, 2, TINTA); q(x - 8, y - 1, 3, 3, TINTA); q(x + 5, y - 1, 3, 3, TINTA); q(x - 1, y, 3, 3, TINTA);
  q(x - 1, y - 6, 2, 5, '#6b7288');
  q(x - 11, y - 12, 3, 2, TINTA); q(x + 8, y - 12, 3, 2, TINTA); q(x - 10, y - 10, 1, 3, TINTA); q(x + 9, y - 10, 1, 3, TINTA);
  q(x - 9, y - 8, 18, 3, TINTA); q(x - 8, y - 8, 16, 2, oscuro(tono, 0.35));
  q(x - 7, y - 14, 14, 8, TINTA); q(x - 6, y - 15, 12, 1, TINTA);
  q(x - 6, y - 14, 12, 7, tono); q(x - 6, y - 14, 12, 1, claro(tono)); q(x + 4, y - 13, 2, 6, oscuro(tono));
  q(x - 3, y - 11, 6, 1, oscuro(tono));
}

export function planta(q, x, y) {
  q(x + 3, y + 12, 8, 6, '#b5532d'); q(x + 3, y + 12, 8, 1, '#dc7a4c');
  for (const [a, b, w, h] of [[5, 1, 4, 11], [1, 4, 4, 5], [9, 3, 4, 6], [3, 6, 8, 5]]) q(x + a, y + b, w, h, '#3c9a4a');
  q(x + 6, y + 2, 1, 8, '#7bd07a'); q(x + 2, y + 5, 1, 3, '#7bd07a');
}

export function cama(q, x, y, id, ocupada) {
  const p = REPARTO[id];
  q(x, y, 16, 30, '#7a4a2c'); q(x + 1, y + 2, 14, 26, '#f4f0e4'); q(x + 2, y + 3, 12, 6, '#fff');
  if (ocupada) {
    q(x + 3, y + 3, 10, 8, p.pelo); q(x + 4, y + 6, 8, 5, p.piel); q(x + 5, y + 8, 2, 1, TINTA); q(x + 9, y + 8, 2, 1, TINTA);
    if (FEMENINO.has(p.peinado)) { q(x + 2, y + 5, 2, 7, p.pelo); q(x + 12, y + 5, 2, 7, p.pelo); }
  }
  const m = ocupada ? 11 : 14;
  q(x + 1, y + m, 14, 29 - m, p.ropa); q(x + 1, y + m, 14, 2, claro(p.ropa, 0.5)); q(x + 12, y + m + 2, 3, 27 - m, oscuro(p.ropa));
  q(x, y + 29, 16, 2, '#553320');
}

export function sofa(q, x, y, w, c) {
  q(x, y, w, 8, oscuro(c, 0.2)); q(x + 3, y + 7, w - 6, 8, c); q(x, y + 4, 5, 13, c); q(x + w - 5, y + 4, 5, 13, c);
  q(x + 3, y + 14, w - 6, 3, oscuro(c, 0.4)); q(x + 2, y, w - 4, 1, claro(c)); q(x + w / 2, y + 8, 1, 6, oscuro(c, 0.3));
}

export function maquinita(q, x, y, t) {
  q(x, y, 18, 28, '#5b2a86'); q(x + 2, y + 2, 14, 4, '#ffd23f'); q(x + 2, y + 7, 14, 9, TINTA);
  q(x + 3 + Math.floor(t * 3) % 9, y + 12, 3, 2, '#6df0a0'); q(x + 5 + Math.floor(t * 2) % 7, y + 8, 2, 2, '#ff5c7a');
  q(x + 1, y + 17, 16, 3, '#8b4fc0'); q(x + 4, y + 17, 2, 2, '#e2323f'); q(x + 11, y + 17, 2, 2, '#7cc8ff');
}

export function cafetera(q, x, y, t) {
  q(x, y + 8, 26, 14, '#8c97a8'); q(x, y + 8, 26, 2, '#dfe6ee'); q(x + 3, y - 2, 10, 11, '#3b3f52'); q(x + 4, y, 3, 2, '#e2323f');
  q(x + 5, y + 5, 6, 4, '#1b1d28'); q(x + 17, y + 3, 5, 5, '#fff'); q(x + 22, y + 4, 1, 3, '#fff');
  if (t % 1.4 < 0.7) q(x + 18, y, 1, 2, '#fff'); else q(x + 20, y - 1, 1, 2, '#fff');
}

export function librero(q, x, y, w, h) {
  q(x, y, w, h, '#7a4a2c');
  for (let r = y + 2; r < y + h - 7; r += 9) {
    q(x + 2, r, w - 4, 7, '#4a2c1c');
    for (let i = 0; i < w - 6; i += 3)
      q(x + 3 + i, r + 1 + (i * 7 + r) % 3, 2, 6 - (i * 7 + r) % 3, ['#d8433b', '#2f74d0', '#f5c211', '#3c9a4a', '#f4f0e4'][(i + r) % 5]);
  }
}
