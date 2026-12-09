import { describe, expect, it } from "vitest";
import { areaGeoJSON, textoHectareas } from "./medicion";

describe("areaGeoJSON", () => {
  it("con menos de 3 puntos no hay área", () => {
    expect(areaGeoJSON([{ lat: 19, lng: -98 }, { lat: 19.1, lng: -98 }])).toBeNull();
  });

  it("pasa a [lng, lat] y cierra el anillo", () => {
    const area = areaGeoJSON([{ lat: 19, lng: -98 }, { lat: 19, lng: -97.9 }, { lat: 19.1, lng: -97.9 }]);
    expect(area).toEqual({ type: "Polygon", coordinates: [[[-98, 19], [-97.9, 19], [-97.9, 19.1], [-98, 19]]] });
  });
});

describe("textoHectareas", () => {
  it("dos decimales y sin valor un guion", () => {
    expect(textoHectareas(1234.5)).toBe("1,234.50 ha");
    expect(textoHectareas(null)).toBe("—");
  });
});
