// Camino más corto sobre una cuadrícula. Un destino ocupado (una silla) sí se puede pisar.
export function crearRejilla(ancho, alto, celda, obstaculos) {
  const w = Math.floor(ancho / celda), h = Math.floor(alto / celda), ocupada = new Uint8Array(w * h);
  for (const [x, y, a, b] of obstaculos)
    for (let j = Math.floor(y / celda); j < Math.min(h, Math.ceil((y + b) / celda)); j++)
      for (let i = Math.floor(x / celda); i < Math.min(w, Math.ceil((x + a) / celda)); i++) ocupada[j * w + i] = 1;
  return { w, h, celda, ocupada };
}

export function celdaDe(r, [x, y]) {
  const lim = (v, m) => Math.max(0, Math.min(m - 1, v));
  // los pies tocan el borde de abajo de la celda
  return lim(Math.floor((y - 2) / r.celda), r.h) * r.w + lim(Math.floor(x / r.celda), r.w);
}

/** Puntos a recorrer desde «desde» hasta «hasta», o null si no se puede llegar. */
export function ruta(r, desde, hasta) {
  const ini = celdaDe(r, desde), fin = celdaDe(r, hasta);
  if (ini === fin) return [hasta];
  const previa = new Int32Array(r.w * r.h).fill(-1), cola = [ini];
  previa[ini] = ini;
  for (let i = 0; i < cola.length && previa[fin] < 0; i++) {
    const k = cola[i], x = k % r.w, y = Math.floor(k / r.w);
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const a = x + dx, b = y + dy, n = b * r.w + a;
      if (a < 0 || b < 0 || a >= r.w || b >= r.h || previa[n] >= 0) continue;
      if (r.ocupada[n] && n !== fin) continue;
      previa[n] = k;
      cola.push(n);
    }
  }
  if (previa[fin] < 0) return null;
  const puntos = [hasta];
  for (let k = previa[fin]; k !== ini; k = previa[k])
    puntos.unshift([(k % r.w) * r.celda + r.celda / 2, Math.floor(k / r.w) * r.celda + r.celda - 2]);
  return puntos;
}
