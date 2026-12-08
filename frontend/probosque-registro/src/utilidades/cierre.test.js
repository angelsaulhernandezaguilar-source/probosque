import { describe, expect, it } from "vitest";
import {
  compromisosDe, etapaDeCierre, padronCsv, resultadoDe, validarCertificado, validarVerificacion,
} from "./cierre";

const HOY = "2026-12-07";

describe("HU-5.2-01 · verificación técnica final", () => {
  it("los compromisos son las obligaciones del contrato del programa, sin revisar", () => {
    const comunes = compromisosDe("guardabosques");
    expect(comunes.length).toBe(5);
    expect(comunes.every((c) => c.cumplido === null)).toBe(true);
    expect(compromisosDe("manejo-forestal").length).toBeGreaterThan(comunes.length); // MFS lleva sus entregables
  });

  it("el resultado sale de los compromisos", () => {
    expect(resultadoDe([{ cumplido: true }, { cumplido: null }])).toBe("");
    expect(resultadoDe([{ cumplido: true }, { cumplido: true }])).toBe("CUMPLE");
    expect(resultadoDe([{ cumplido: true }, { cumplido: false }])).toBe("NO_CUMPLE");
  });

  it("pide todo lo necesario para firmar", () => {
    const base = { fecha: "2026-12-01", compromisos: [{ texto: "a", cumplido: true }], firmante: "Ana", cargo: "Jefa" };
    expect(validarVerificacion(base, { hoy: HOY })).toEqual({});
    expect(validarVerificacion({ ...base, fecha: "2026-12-31" }, { hoy: HOY }).fecha).toMatch(/posterior/);
    expect(validarVerificacion({ ...base, compromisos: [{ texto: "a", cumplido: null }] }, { hoy: HOY }).compromisos).toBeTruthy();
    expect(validarVerificacion({ ...base, compromisos: [{ texto: "a", cumplido: false }] }, { hoy: HOY }).observaciones).toBeTruthy();
    expect(validarVerificacion({ ...base, firmante: " " }, { hoy: HOY }).firmante).toBeTruthy();
    expect(validarVerificacion({ ...base, acta: { name: "foto.jpg" } }, { hoy: HOY }).acta).toMatch(/PDF/);
  });
});

describe("HU-5.1-01 · etapa del cierre", () => {
  it("sigue el orden verificación → cierre", () => {
    expect(etapaDeCierre({})).toBe("SIN_VERIFICAR");
    expect(etapaDeCierre({ verificacion: { resultado: "NO_CUMPLE" } })).toBe("NO_CUMPLE");
    expect(etapaDeCierre({ verificacion: { resultado: "CUMPLE" } })).toBe("POR_CERRAR");
    expect(etapaDeCierre({ cierre: { resultado: "CONCLUIDO" } })).toBe("CONCLUIDO");
    expect(etapaDeCierre({ cierre: { resultado: "NO_CONCLUIDO" } })).toBe("NO_CONCLUIDO");
  });
});

describe("HU-5.3-01 · archivo del Padrón Único", () => {
  it("arma el CSV con encabezados y escapa comas y comillas", () => {
    const csv = padronCsv([{ folio_proyecto: "MFS-2026-P001", nombre: 'Ejido "El Oyamel", S.C.', monto_aprobado: "625000.00" }]);
    const [encabezado, renglon] = csv.replace("﻿", "").split("\r\n");
    expect(encabezado.startsWith("Folio de proyecto,Folio de solicitud")).toBe(true);
    expect(renglon).toContain('"Ejido ""El Oyamel"", S.C."');
    expect(renglon.startsWith("MFS-2026-P001,")).toBe(true);
  });
});

describe("HU-5.5-01 · formalización del certificado", () => {
  const base = { firmantes: "Director General", firmadoEl: "2026-12-05", archivoFirmado: { name: "cert.pdf" } };
  it("pide firmantes, fecha válida y el PDF firmado", () => {
    expect(validarCertificado(base, { generadoEl: "2026-12-01", hoy: HOY })).toEqual({});
    expect(validarCertificado({ ...base, firmantes: "\n " }, { hoy: HOY }).firmantes).toBeTruthy();
    expect(validarCertificado({ ...base, firmadoEl: "2026-11-30" }, { generadoEl: "2026-12-01", hoy: HOY }).firmadoEl).toMatch(/anterior/);
    expect(validarCertificado({ ...base, archivoFirmado: undefined }, { hoy: HOY }).archivoFirmado).toBeTruthy();
    expect(validarCertificado({ ...base, archivoFirmado: undefined }, { hoy: HOY, yaTieneArchivo: true })).toEqual({});
  });
});
