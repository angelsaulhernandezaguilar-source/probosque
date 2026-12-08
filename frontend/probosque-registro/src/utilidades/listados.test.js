import { describe, expect, it } from "vitest";
import { asignarPresupuesto, folioProyecto, ordenCronologico, ordenPrioridad, RESULTADO } from "./listados";

describe("asignarPresupuesto", () => {
  it("aprueba en orden y va restando del techo presupuestal", () => {
    const { filas, comprometido, disponible } = asignarPresupuesto(
      [{ id: 1, monto: 40000 }, { id: 2, monto: 50000 }, { id: 3, monto: 30000 }],
      100000
    );
    expect(filas.map((f) => f.resultado)).toEqual([RESULTADO.APROBADA, RESULTADO.APROBADA, RESULTADO.ESPERA]);
    expect(filas.map((f) => f.restante)).toEqual([60000, 10000, 10000]);
    expect(comprometido).toBe(90000);
    expect(disponible).toBe(10000);
  });

  it("manda a lista de espera a la que no cabe y sigue con las que sí caben", () => {
    const { filas } = asignarPresupuesto(
      [{ id: 1, monto: 80000 }, { id: 2, monto: 50000 }, { id: 3, monto: 20000 }],
      100000
    );
    expect(filas.map((f) => f.resultado)).toEqual([RESULTADO.APROBADA, RESULTADO.ESPERA, RESULTADO.APROBADA]);
  });

  it("aprueba los apoyos en especie (monto 0) sin gastar presupuesto y marca las que no tienen monto", () => {
    const { filas, comprometido } = asignarPresupuesto(
      [{ id: 1, monto: 0 }, { id: 2, monto: "" }, { id: 3, monto: 10.1 }, { id: 4, monto: 10.2 }],
      20.3
    );
    expect(filas.map((f) => f.resultado)).toEqual([
      RESULTADO.APROBADA, RESULTADO.SIN_MONTO, RESULTADO.APROBADA, RESULTADO.APROBADA,
    ]);
    expect(comprometido).toBe(20.3); // sin errores de redondeo de decimales
  });

  it("sin techo presupuestal todo lo que cuesta queda en espera", () => {
    const { filas } = asignarPresupuesto([{ id: 1, monto: 5000 }], "");
    expect(filas[0].resultado).toBe(RESULTADO.ESPERA);
  });
});

describe("ordenCronologico y folioProyecto", () => {
  it("ordena por fecha de registro y luego por id", () => {
    const orden = ordenCronologico([
      { id: 3, registradaEl: "2026-11-02" },
      { id: 2, registradaEl: "2026-11-01" },
      { id: 1, registradaEl: "2026-11-02" },
    ]);
    expect(orden.map((s) => s.id)).toEqual([2, 1, 3]);
  });

  it("arma el folio de proyecto con consecutivo de tres dígitos", () => {
    expect(folioProyecto("PS", 2026, 7)).toBe("PS-2026-P007");
  });
});

describe("ordenPrioridad", () => {
  it("primero el puntaje técnico más alto; si empatan, la que se registró antes (RO MFS 8.1.1.3)", () => {
    const orden = ordenPrioridad([
      { id: 1, registradaEl: "2026-02-10", puntajeTecnico: 80 },
      { id: 2, registradaEl: "2026-02-05", puntajeTecnico: 95 },
      { id: 3, registradaEl: "2026-02-01", puntajeTecnico: 80 },
      { id: 4, registradaEl: "2026-01-20", puntajeTecnico: null },
    ]).map((s) => s.id);
    expect(orden).toEqual([2, 3, 1, 4]);
  });

  it("sin puntajes queda el orden cronológico", () => {
    const solicitudes = [
      { id: 2, registradaEl: "2026-02-05" },
      { id: 1, registradaEl: "2026-02-01" },
    ];
    expect(ordenPrioridad(solicitudes).map((s) => s.id)).toEqual([1, 2]);
  });
});

describe("desempate por fecha y hora", () => {
  it("con el mismo puntaje y el mismo día va primero la que llegó antes", () => {
    const orden = ordenPrioridad([
      { id: 1, registradaEl: "2026-11-02", recibidaEn: "2026-11-02T13:40:00-06:00", puntajeTecnico: 50 },
      { id: 2, registradaEl: "2026-11-02", recibidaEn: "2026-11-02T09:15:00-06:00", puntajeTecnico: 50 },
      { id: 3, registradaEl: "2026-11-03", recibidaEn: "2026-11-03T08:00:00-06:00", puntajeTecnico: 75 },
    ]);
    expect(orden.map((s) => s.id)).toEqual([3, 2, 1]);
  });
});
