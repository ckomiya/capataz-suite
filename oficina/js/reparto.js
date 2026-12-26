// Nombre y aspecto de cada personaje. Cambiar algo aquí no toca el resto del código.
// peinado: barba, corto, punta, casco, lentes, largo, cola, mono
export const REPARTO = {
  w1: { nombre: 'BRUNO', rol: 'Programador', peinado: 'barba', pelo: '#6b4226', ropa: '#d8433b', piel: '#f2bd8c' },
  w2: { nombre: 'TEO', rol: 'Programador', peinado: 'corto', pelo: '#2b2233', ropa: '#2f74d0', piel: '#c98a5b' },
  w3: { nombre: 'LEO', rol: 'Programador', peinado: 'punta', pelo: '#e0a52e', ropa: '#3c9a4a', piel: '#f7cda2' },
  capataz: { nombre: 'CAPATAZ', rol: 'Capataz', peinado: 'casco', pelo: '#f5c211', ropa: '#e87a1d', piel: '#dca271' },
  analista: { nombre: 'CLAUDIO', rol: 'Líder analista', peinado: 'lentes', pelo: '#8b8fa3', ropa: '#4a4a78', piel: '#f2c79d' },
  r1: { nombre: 'VERA', rol: 'QA', peinado: 'largo', pelo: '#c9502c', ropa: '#7a48b8', piel: '#f9d2ae' },
  r2: { nombre: 'NOA', rol: 'QA', peinado: 'cola', pelo: '#2b2233', ropa: '#d64b8c', piel: '#b97a4e' },
  r3: { nombre: 'IRIS', rol: 'QA', peinado: 'mono', pelo: '#f0cf6b', ropa: '#1f9c9c', piel: '#f7cda2' },
};
export const FEMENINO = new Set(['largo', 'cola', 'mono']);
// Con qué trabaja cada uno. El capataz y el líder analista son siempre los mismos.
export const PROGRAMA = { opencode: 'OpenCode', kilo: 'Kilo', claude: 'Claude Code' };
export const PROGRAMA_FIJO = { capataz: 'Programa propio, sin IA', analista: 'Claude Code' };
// Alias públicos, del proyecto 1 al 6.
export const PROYECTOS = ['Aurora', 'Brújula', 'Cometa', 'Delta', 'Eclipse', 'Faro'];
