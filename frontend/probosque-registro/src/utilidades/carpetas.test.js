import { describe, expect, it } from "vitest";
import { ROLES, ROLES_EXPEDIENTE, CUENTAS_DEMO } from "../datos/usuarios";
import { CARPETAS, carpetasDe, veExpedienteCompleto } from "./carpetas";

const claves = (rol) => carpetasDe(rol).map((c) => c.clave);

describe("carpetas del expediente por rol (RO RHF 9.4 y 10.1)", () => {
  it("son 13 carpetas con clave única y fundamento", () => {
    expect(CARPETAS).toHaveLength(13);
    expect(new Set(CARPETAS.map((c) => c.clave)).size).toBe(13);
    CARPETAS.forEach((c) => expect(c.fundamento).toBeTruthy());
  });

  it("la supervisión y el profesor ven el expediente completo", () => {
    [ROLES.COMITE, ROLES.DIRECCION, ROLES.CONTROL].forEach((rol) => {
      expect(veExpedienteCompleto(rol)).toBe(true);
      expect(carpetasDe(rol)).toHaveLength(13);
    });
  });

  it("los roles operativos solo ven lo suyo", () => {
    expect(claves(ROLES.CAMPO)).toEqual(["solicitud", "campo", "contrato", "planta", "seguimiento", "historial"]);
    expect(claves(ROLES.VIVERO)).toEqual(["comite", "planta", "historial"]);
    expect(claves(ROLES.FINANZAS)).toEqual(["comite", "contrato", "bancarios", "pagos", "reintegros", "historial"]);
    expect(claves(ROLES.TECNICO)).toContain("tecnico");
    expect(claves(ROLES.JURIDICO)).not.toContain("tecnico"); // el dictamen técnico es del Área Técnica
    expect(claves(ROLES.DELEGACION)).not.toContain("bancarios"); // datos personales: solo quien paga
    [ROLES.DELEGACION, ROLES.CAMPO, ROLES.TECNICO, ROLES.JURIDICO, ROLES.VIVERO, ROLES.SERVICIOS, ROLES.FINANZAS]
      .forEach((rol) => expect(veExpedienteCompleto(rol)).toBe(false));
  });

  it("todo rol con acceso al expediente tiene al menos el historial; beneficiario y Presidencia no tienen carpetas", () => {
    ROLES_EXPEDIENTE.forEach((rol) => expect(claves(rol)).toContain("historial"));
    expect(carpetasDe(ROLES.SOLICITANTE)).toEqual([]);
    expect(carpetasDe(ROLES.PRESIDENTE)).toEqual([]);
  });

  it("hay cuenta demo para el profesor", () => {
    expect(CUENTAS_DEMO.find((c) => c.rol === ROLES.CONTROL)?.correo).toBe("control@probosque.test");
  });
});
