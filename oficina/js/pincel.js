export const TINTA = '#20182c';
export const lienzo = (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h });
export const pincel = x => (a, b, w, h, c) => { x.fillStyle = c; x.fillRect(Math.round(a), Math.round(b), w, h); };
export const mezcla = (a, b, t) => '#' + [1, 3, 5].map(i => Math.round(parseInt(a.slice(i, i + 2), 16) * (1 - t) +
  parseInt(b.slice(i, i + 2), 16) * t).toString(16).padStart(2, '0')).join('');
export const oscuro = (c, t = 0.28) => mezcla(c, '#1a1440', t);
export const claro = (c, t = 0.3) => mezcla(c, '#fff8e0', t);
export const rubor = c => mezcla(c, '#a04a3a', 0.25);
