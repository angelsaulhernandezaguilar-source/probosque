import { describe, expect, it } from "vitest";
import { DELEGACIONES_FORESTALES, delegacionDelPredio } from "./delegacionesForestales";
import { DELEGACIONES } from "./catalogos";
import { MUNICIPIOS } from "./municipios";

// Cuadrito de ~100 m alrededor de un punto [lng, lat]
const predioEn = ([x, y]) => ({
  type: "MultiPolygon",
  coordinates: [[[[x, y], [x + 0.001, y], [x + 0.001, y + 0.001], [x, y + 0.001], [x, y]]]],
});

describe("contornos de las delegaciones forestales", () => {
  it("son las 9 del catálogo y cubren los 125 municipios", () => {
    expect(DELEGACIONES_FORESTALES.features.map((f) => f.properties.nombre)).toEqual(DELEGACIONES);
    expect(DELEGACIONES_FORESTALES.features.flatMap((f) => f.properties.municipios)).toHaveLength(MUNICIPIOS.length);
  });

  it("ubica el predio en su delegación", () => {
    expect(delegacionDelPredio(predioEn([-98.7525, 19.1265]))?.nombre).toBe("Amecameca");
    expect(delegacionDelPredio(predioEn([-99.6557, 19.2826]))?.nombre).toBe("Toluca");
    expect(delegacionDelPredio(predioEn([-100.1333, 19.195]))?.nombre).toBe("Valle de Bravo");
    expect(delegacionDelPredio(predioEn([-99.8747, 19.7975]))?.nombre).toBe("Atlacomulco");
    expect(delegacionDelPredio(predioEn([-99.239, 19.475]))?.nombre).toBe("Naucalpan");
  });

  it("regresa null fuera del Edomex o sin polígono", () => {
    expect(delegacionDelPredio(predioEn([-103.35, 20.67]))).toBeNull(); // Guadalajara
    expect(delegacionDelPredio(null)).toBeNull();
  });
});
