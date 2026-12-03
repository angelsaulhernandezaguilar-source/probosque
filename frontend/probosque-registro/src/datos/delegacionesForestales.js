import DELEGACIONES_FORESTALES from "./delegacionesForestales.json";
import { DELEGACIONES } from "./catalogos";

// Contorno de las 9 Delegaciones Regionales Forestales para dibujarlas en el mapa.
// Los municipios de cada una son los de datos/municipios.js (RO 2026, num. 8.1.3); el contorno se
// armó uniendo los límites municipales del INEGI (ver scripts/generar_delegaciones_forestales.py).
// Cada feature: properties = { nombre: "Toluca", direccion, telefono, municipios: [...] }
export { DELEGACIONES_FORESTALES };

// Un color por delegación, en el orden del catálogo
const COLORES = ["#1f77b4", "#d62728", "#2ca02c", "#9467bd", "#ff7f0e", "#8c564b", "#e377c2", "#17becf", "#bcbd22"];
export const colorDeDelegacion = (nombre) => COLORES[DELEGACIONES.indexOf(nombre)] ?? "#555";

// ¿El punto [lng, lat] cae dentro del anillo? (algoritmo de rayo: cuenta cuántos bordes cruza)
function dentroDeAnillo([x, y], anillo) {
  let dentro = false;
  for (let i = 0, j = anillo.length - 1; i < anillo.length; j = i++) {
    const [xi, yi] = anillo[i];
    const [xj, yj] = anillo[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) dentro = !dentro;
  }
  return dentro;
}

// Un MultiPolygon es [polígono][anillo][punto]; el anillo 0 es el contorno y los demás son huecos
const dentroDeMultipoligono = (punto, coordenadas) =>
  coordenadas.some(
    ([contorno, ...huecos]) => dentroDeAnillo(punto, contorno) && !huecos.some((h) => dentroDeAnillo(punto, h))
  );

// Centro aproximado del predio: promedio de los vértices de su primer contorno
function centroDelPredio(poligono) {
  const geometria = poligono?.type === "Feature" ? poligono.geometry : poligono;
  const contorno =
    geometria?.type === "Polygon" ? geometria.coordinates[0]
    : geometria?.type === "MultiPolygon" ? geometria.coordinates[0]?.[0]
    : null;
  if (!contorno?.length) return null;
  const [sx, sy] = contorno.reduce(([ax, ay], [x, y]) => [ax + x, ay + y], [0, 0]);
  return [sx / contorno.length, sy / contorno.length];
}

// Delegación (properties de la feature) donde está el predio, o null si cae fuera del Estado de México
export function delegacionDelPredio(poligono) {
  const centro = centroDelPredio(poligono);
  if (!centro) return null;
  const encontrada = DELEGACIONES_FORESTALES.features.find((f) => dentroDeMultipoligono(centro, f.geometry.coordinates));
  return encontrada?.properties ?? null;
}
