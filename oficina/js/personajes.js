// Personajes: se pintan planos y el contorno se agrega solo. Pies en y=36, centro en x=13.
import { FEMENINO, REPARTO } from './reparto.js';
import { TINTA, claro, lienzo, oscuro, pincel, rubor } from './pincel.js';

const W = 26, H = 38, guardados = new Map();

/** pose: front, back, side (mira a la izquierda), sentado (de espaldas), sofa (de frente). */
export function personaje(id, pose, cuadro) {
  const clave = `${id}/${pose}/${cuadro}`;
  if (!guardados.has(clave)) guardados.set(clave, dibujar(REPARTO[id], pose, cuadro));
  return guardados.get(clave);
}

function dibujar(p, pose, f) {
  const c = lienzo(W, H), x = c.getContext('2d');
  pintar(pincel(x), p, pose, f);
  const d = x.getImageData(0, 0, W, H), o = new Uint8ClampedArray(d.data);
  const lleno = (a, b) => a >= 0 && b >= 0 && a < W && b < H && o[(b * W + a) * 4 + 3] > 0;
  for (let b = 0; b < H; b++) for (let a = 0; a < W; a++)
    if (!lleno(a, b) && (lleno(a - 1, b) || lleno(a + 1, b) || lleno(a, b - 1) || lleno(a, b + 1)))
      d.data.set([32, 24, 44, 255], (b * W + a) * 4);
  x.putImageData(d, 0, 0);
  return c;
}

function pintar(q, p, pose, f) {
  const sentado = pose === 'sentado', sofa = pose === 'sofa', b = pose === 'back' || sentado, s = pose === 'side', e = p.peinado;
  const P = p.pelo, P2 = oscuro(P), P3 = claro(P), R = p.ropa, R2 = oscuro(R), R3 = claro(R, 0.22), S = p.piel, S2 = rubor(S);
  const fem = FEMENINO.has(e), pant = fem ? '#3b3358' : '#39435e', zap = '#5a3524', paso = f % 2;
  // piernas
  if (sofa) { q(8, 30, 4, 3, pant); q(14, 30, 4, 3, pant); q(8, 33, 4, 2, zap); q(14, 33, 4, 2, zap); }
  else if (!sentado) {
    q(9, 31, 3, paso ? 4 : 5, pant); q(14, 31, 3, paso ? 5 : 4, pant);
    q(9, paso ? 34 : 35, 3, 1, zap); q(14, paso ? 35 : 34, 3, 1, zap);
  }
  // torso y brazos
  q(8, 22, 10, 9, R); q(8, 29, 10, 2, R2); q(16, 22, 2, 9, R2); q(8, 22, 8, 1, R3);
  if (sentado) {          // brazos hacia el teclado
    q(5, 22 + paso, 3, 5, R); q(18, 23 - paso, 3, 5, R2); q(5, 21 + paso, 2, 1, S); q(19, 22 - paso, 2, 1, S);
  } else { q(6, 23, 2, 6, R); q(18, 23, 2, 6, R2); q(6, 29, 2, 1, S); q(18, 29, 2, 1, S); }
  if (fem && !b) { q(11, 22, 4, 2, S); if (!sofa) q(8, 31, 10, 2, R2); }
  if (e === 'lentes' && !b) { q(12, 22, 2, 2, '#fff'); q(12, 24, 2, 5, '#c8323c'); }
  if (e === 'casco') { q(9, 23, 1, 7, '#ffe45c'); q(16, 23, 1, 7, '#ffe45c'); q(8, 27, 10, 1, '#ffe45c'); }
  if (e === 'barba' && !b) q(12, 23, 2, 3, R2);
  // cabeza
  q(7, 10, 12, 11, S); q(8, 21, 10, 1, S2); q(17, 13, 2, 8, S2);
  q(7, 8, 12, 5, P); q(8, 7, 10, 1, P); q(9, 8, 6, 1, P3); q(6, 10, 1, 6, P); q(19, 10, 1, 6, P2);
  if (b) { q(6, 9, 14, 10, P); q(8, 19, 10, 2, P2); q(9, 10, 5, 1, P3); q(17, 10, 3, 9, P2); }
  else if (s) { q(13, 9, 7, 9, P); q(17, 10, 3, 8, P2); q(8, 15, 2, 3, TINTA); q(8, 15, 1, 1, '#fff'); }
  else {
    q(9, 15, 2, 3, TINTA); q(15, 15, 2, 3, TINTA); q(9, 15, 1, 1, '#fff'); q(15, 15, 1, 1, '#fff');
    q(12, 19, 2, 1, S2); q(7, 13, 2, 1, P); q(17, 13, 2, 1, P);
    if (fem) { q(8, 18, 1, 1, '#f08a80'); q(17, 18, 1, 1, '#f08a80'); }
  }
  // peinados
  if (e === 'largo') { q(5, 11, 2, 14, P); q(19, 11, 2, 14, P2); if (b) { q(6, 16, 14, 10, P); q(16, 16, 4, 10, P2); } }
  if (e === 'cola') { q(20, 9, 3, 4, P); q(21, 13, 2, 8, P2); q(19, 9, 1, 3, R); }
  if (e === 'mono') { q(10, 3, 6, 4, P); q(11, 3, 3, 1, P3); q(10, 6, 6, 1, R); }
  if (e === 'punta') { q(7, 5, 2, 3, P); q(11, 4, 2, 4, P); q(15, 5, 2, 3, P); q(18, 7, 2, 2, P2); }
  if (e === 'casco') { q(6, 7, 14, 5, P); q(8, 5, 10, 2, P); q(5, 12, 16, 1, P2); q(12, 4, 2, 7, P3); }
  if (e === 'barba' && !b) { q(7, 18, 12, 3, P); q(11, 18, 4, 1, S2); q(9, 21, 8, 1, P2); }
  if (e === 'lentes' && !b) {
    if (s) { q(7, 14, 5, 1, TINTA); q(7, 18, 5, 1, TINTA); }
    else { q(8, 14, 4, 1, TINTA); q(14, 14, 4, 1, TINTA); q(8, 18, 4, 1, TINTA); q(14, 18, 4, 1, TINTA); q(12, 15, 2, 1, TINTA); }
  }
}
