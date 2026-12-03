import { describe, expect, it } from "vitest";
import { ESTADO_CONTRATO, estadoContrato, numeroContrato, validarContrato } from "./contratos";

describe("estadoContrato", () => {
  it("pasa de por generar a generado y a validado", () => {
    expect(estadoContrato(undefined)).toBe(ESTADO_CONTRATO.POR_GENERAR);
    expect(estadoContrato({ generadoEl: "2026-12-01" })).toBe(ESTADO_CONTRATO.GENERADO);
    expect(estadoContrato({ generadoEl: "2026-12-01", validadoEl: "2026-12-02" })).toBe(ESTADO_CONTRATO.VALIDADO);
  });
});

describe("validarContrato", () => {
  it("acepta superficie y fundamento correctos", () => {
    expect(validarContrato({ superficie: "10", fundamento: "RO numeral 10.1" }, 12)).toEqual({});
  });

  it("pide superficie mayor que cero y fundamento legal", () => {
    const errores = validarContrato({ superficie: "", fundamento: "   " });
    expect(Object.keys(errores)).toEqual(["superficie", "fundamento"]);
    expect(validarContrato({ superficie: "0", fundamento: "x" }).superficie).toBeTruthy();
  });

  it("no deja aprobar más superficie de la solicitada", () => {
    expect(validarContrato({ superficie: "15", fundamento: "x" }, 12).superficie).toContain("12 ha");
    expect(validarContrato({ superficie: "15", fundamento: "x" }, null)).toEqual({});
  });
});

describe("numeroContrato", () => {
  it("se arma con el folio de proyecto", () => {
    expect(numeroContrato("PS-2026-P001")).toBe("CA-PS-2026-P001");
  });
});

// ---------- Vista del Comité ----------
import { contratoParaEnviar, envioDeContrato, listasParaContrato } from "./contratos";

const historial = (...estados) => estados.map(([estado, fecha, extra]) => ({ estado, fecha, nota: "", ...extra }));
const aprobada = (id, extra = {}) => ({
  id, folio: `MFS-2026-000${id}`, resultado: "APROBADA", folioProyecto: `MFS-2026-P00${id}`,
  programa: "manejo-forestal", ejercicio: "2026", fecha: "2026-11-20", monto: 65000, ...extra,
});
const conDictamen = (id, extraHistorial = []) => ({
  id, estado: "JURIDICO_FAVORABLE", superficiePredio: "120",
  historial: historial(["RECIBIDA", "2026-10-01"], ["EN_DICTAMEN", "2026-10-05"], ["JURIDICO_FAVORABLE", "2026-10-20"], ...extraHistorial),
});

describe("listasParaContrato", () => {
  it("solo deja las que cumplen ventanilla, dictamen favorable y listado definitivo", () => {
    const solicitudes = [
      conDictamen(1),
      conDictamen(2),
      { id: 3, estado: "JURIDICO_FAVORABLE", historial: historial(["RECIBIDA", "2026-10-01"]) }, // sin ventanilla
      { ...conDictamen(4), estado: "NO_FACTIBLE" },
    ];
    const resultados = [aprobada(1), aprobada(2, { resultado: "ESPERA", folioProyecto: "" }), aprobada(3), aprobada(4)];
    const filas = listasParaContrato(resultados, solicitudes);
    expect(filas.map((f) => f.id)).toEqual([1]);
    expect(filas[0].fechas).toEqual({ ventanilla: "2026-10-05", dictamen: "2026-10-20", listado: "2026-11-20" });
    expect(filas[0].envio).toBeNull();
  });

  it("encuentra el último envío del contrato en el historial", () => {
    const s = conDictamen(1, [
      ["JURIDICO_FAVORABLE", "2026-11-21", { evento: "CONTRATO_ENVIADO" }],
      ["JURIDICO_FAVORABLE", "2026-11-25", { evento: "CONTRATO_ENVIADO" }],
    ]);
    expect(envioDeContrato(s).fecha).toBe("2026-11-25");
  });
});

describe("contratoParaEnviar", () => {
  it("usa lo que capturó Jurídico o, si no hay, la superficie solicitada", () => {
    const r = aprobada(1);
    const s = conDictamen(1);
    expect(contratoParaEnviar(r, s, undefined, "2026-12-02")).toMatchObject({
      numero: "CA-MFS-2026-P001", superficie: 120, generadoEl: "2026-12-02",
    });
    expect(contratoParaEnviar(r, s, { superficie: 100, fundamento: "RO MFS" }, "2026-12-02")).toMatchObject({
      superficie: 100, fundamento: "RO MFS",
    });
  });
});
