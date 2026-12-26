// Medidas de la sala, en píxeles del dibujo. Un punto es donde el personaje apoya los pies.
export const ANCHO = 400;
export const ALTO = 264;
export const CELDA = 8;

export const ESCRITORIOS = {
  w1: [14, 70], w2: [62, 70], w3: [110, 70],
  capataz: [180, 66], analista: [180, 138],
  r1: [252, 70], r2: [300, 70], r3: [348, 70],
};
export const ANCHO_MESA = { capataz: 40, analista: 40 };
export const anchoMesa = id => ANCHO_MESA[id] ?? 38;

export const asiento = id => [ESCRITORIOS[id][0] + 20, ESCRITORIOS[id][1] + 45];
export const junto = id => [ESCRITORIOS[id][0] + 20, ESCRITORIOS[id][1] + 58];

const ORDEN = Object.keys(ESCRITORIOS);
export const cama = id => [236 + ORDEN.indexOf(id) * 20, 206];
export const pieDeCama = id => [cama(id)[0] + 8, 250];

// Dónde descansar. «con» es el otro lugar de una conversación.
export const DESCANSOS = [
  { p: [30, 194], pose: 'front', hace: 'cafe' },
  { p: [92, 188], pose: 'back', hace: 'juego' },
  { p: [122, 224], pose: 'sofa', hace: 'libro' },
  { p: [146, 224], pose: 'sofa', hace: 'tele' },
  { p: [262, 164], pose: 'der', hace: 'charla', con: 5 },
  { p: [280, 164], pose: 'side', hace: 'charla', con: 4 },
  { p: [26, 142], pose: 'side', hace: 'regar' },
  { p: [342, 177], pose: 'back', hace: 'mirar' },
  { p: [160, 72], pose: 'back', hace: 'ventana' },
  { p: [240, 72], pose: 'back', hace: 'ventana' },
  { p: [58, 194], pose: 'front', hace: 'cafe' },
];

export const VENTANAS = [[16, 8, 60, 32], [90, 8, 60, 32], [250, 8, 60, 32], [324, 8, 60, 32]];
export const LIBRERO = [312, 130, 60, 34];

export const OBSTACULOS = [
  [0, 0, ANCHO, 64],                                   // pared
  ...ORDEN.flatMap(id => {
    const [x, y] = ESCRITORIOS[id];
    return [[x, y - 2, anchoMesa(id), 24], [x + 12, y + 30, 16, 14]];   // mesa y silla
  }),
  [14, 162, 60, 22], [84, 152, 18, 26],                // cafetería y maquinita
  [106, 206, 56, 12], [60, 220, 24, 12],               // sofá y mesita
  [2, 124, 14, 18], [204, 208, 14, 18],                // plantas
  LIBRERO,
  [222, 186, 178, 14], [222, 186, 4, 52],              // paredes del dormitorio; la puerta queda abajo
  [232, 206, 164, 32],                                 // camas
];
