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
