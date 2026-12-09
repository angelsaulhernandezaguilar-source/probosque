// HU-2.3-01 · Medir un área en el mapa del dictamen técnico.
// Leaflet da los puntos como { lat, lng }; GeoJSON (lo que entiende PostGIS) los quiere como [lng, lat]
// y pide que el anillo termine en el mismo punto donde empieza.
export function areaGeoJSON(puntos) {
  if (puntos.length < 3) return null;
  const anillo = puntos.map(({ lat, lng }) => [lng, lat]);
  return { type: "Polygon", coordinates: [[...anillo, anillo[0]]] };
}

// 12.3456 → "12.35 ha" · null → "—"
export const textoHectareas = (valor) =>
  valor === null || valor === undefined
    ? "—"
    : `${Number(valor).toLocaleString("es-MX", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ha`;
