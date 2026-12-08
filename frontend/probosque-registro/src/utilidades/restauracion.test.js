import { describe, expect, it } from "vitest";
import { actaVerificacionDe, diagnosticoTecnicoDe, seccionesDeTablas } from "./documentos";
import { planta, resultadoVerificacion, validarDiagnostico, validarVerificacion } from "./restauracion";

// Misma forma que GET /api/diagnosticos/guia/
const guia = {
  conceptos: [
    { concepto: "BOSQUES_AGUA", nombre: "Bosques de agua", pedidas: 4, lleva_planta: true },
    { concepto: "PRESERVACION", nombre: "Preservación", pedidas: 2, lleva_planta: false },
  ],
  listas: [{ clave: "SELECCION", titulo: "Selección", criterios: [{ numero: "b", texto: "Sin cambio de uso" }] }],
  plantas_por_hectarea: [
    { cobertura_hasta: "30", minimo: { TEMPLADA: 600, CALIDA: 500 }, maximo: 800 },
    { cobertura_hasta: "49", minimo: { TEMPLADA: 250, CALIDA: 200 }, maximo: 400 },
  ],
  sobrevivencia_minima: { TEMPLADA: "70", CALIDA: "40" },
};
const datos = {
  fechaVisita: "2026-11-20", tecnico: "Ing. Ruiz", zonaClimatica: "TEMPLADA", tipoVegetacion: "Pino",
  coberturaArborea: "25", sobrevivencia: "80", observaciones: "",
};
const base = { datos, superficies: { BOSQUES_AGUA: 4, PRESERVACION: 2 }, respuestas: { SELECCION: { b: true } }, guia,
  hoy: "2026-12-01", registradaEl: "2026-11-02", conPoligono: true, conFotos: true };

describe("planta por hectárea (RO RHF 10.1 s)", () => {
  it("usa el rango de la cobertura y solo los conceptos con planta", () => {
    expect(planta(guia, datos, base.superficies)).toEqual({ porHa: [600, 800], hectareas: 4, minimo: 2400, maximo: 3200 });
  });
  it("con 40% de cobertura en zona cálida baja la densidad", () => {
    expect(planta(guia, { coberturaArborea: 40, zonaClimatica: "CALIDA" }, base.superficies).porHa).toEqual([200, 400]);
  });
  it("con más de 49% no hay planta (no es elegible)", () => {
    expect(planta(guia, { coberturaArborea: 60, zonaClimatica: "TEMPLADA" }, base.superficies)).toBeNull();
  });
});

describe("Diagnóstico Técnico (HU-2.2-01)", () => {
  it("completo no tiene errores", () => {
    expect(validarDiagnostico(base)).toEqual({});
  });
  it("no deja pasar más hectáreas de las que pidió", () => {
    const errores = validarDiagnostico({ ...base, superficies: { BOSQUES_AGUA: 5, PRESERVACION: 2 } });
    expect(errores["ha-BOSQUES_AGUA"]).toMatch(/4 ha/);
  });
  it("Preservación pide sobrevivencia; sin polígono ni fotos no se guarda", () => {
    const errores = validarDiagnostico({ ...base, datos: { ...datos, sobrevivencia: "" }, conPoligono: false, conFotos: false });
    expect(Object.keys(errores).sort()).toEqual(["fotos", "poligono", "sobrevivencia"]);
  });
  it("todos los criterios de campo deben contestarse", () => {
    expect(validarDiagnostico({ ...base, respuestas: {} }).respuestas).toMatch(/faltan 1/);
  });
  it("la visita no puede ser futura ni anterior al registro", () => {
    expect(validarDiagnostico({ ...base, datos: { ...datos, fechaVisita: "2026-12-05" } }).fechaVisita).toMatch(/posterior/);
    expect(validarDiagnostico({ ...base, datos: { ...datos, fechaVisita: "2026-10-01" } }).fechaVisita).toMatch(/anterior/);
  });
});

describe("Verificación final (HU-5.2-01)", () => {
  const lista = [{ clave: "obligatoria", texto: "Hizo la actividad", fundamento: "RO 7.2" }];
  const calcular = (trabajada, respuestas = { obligatoria: true }) =>
    resultadoVerificacion({ superficieTrabajada: trabajada, superficieContratada: 4, montoAprobado: 14000, respuestas, lista });

  it("100% → concluido con el apoyo completo", () => {
    expect(calcular(4)).toEqual({ porcentaje: 100, resultado: "CONCLUIDO", montoFinal: 14000 });
  });
  it("85% → ajuste proporcional", () => {
    expect(calcular(3.4)).toEqual({ porcentaje: 85, resultado: "AJUSTE", montoFinal: 11900 });
  });
  it("menos de 70% o un No en la lista → incumplimiento (solo lo ya ministrado)", () => {
    expect(calcular(2).resultado).toBe("INCUMPLIMIENTO");
    expect(calcular(4, { obligatoria: false })).toEqual({ porcentaje: 100, resultado: "INCUMPLIMIENTO", montoFinal: 9800 });
  });
  it("no deja capturar más superficie que la del contrato", () => {
    const errores = validarVerificacion({
      datos: { fechaVisita: "2026-11-30", tecnico: "Ing. Ruiz", superficieTrabajada: "5", firmo: true },
      respuestas: { obligatoria: true }, guia: { lista, superficie_contratada: "4" }, hoy: "2026-12-01", conFotos: true,
    });
    expect(errores).toEqual({ superficieTrabajada: "No puede pasar de la superficie del contrato (4 ha)." });
  });
});

describe("documentos PDF de Restauración", () => {
  const solicitud = { folio: "RHF-2026-0008", registradaEl: "2026-11-02", respuestas: { nombres: "Ana" }, documentos: [] };
  const convocatoria = { programa: "restauracion" };

  it("las listas se imprimen con su respuesta", () => {
    expect(seccionesDeTablas(guia.listas, { SELECCION: { b: false } })[0].lista).toEqual(["b) Sin cambio de uso: No"]);
  });
  it("el Diagnóstico Técnico lleva superficies, planta y motivos", () => {
    const doc = diagnosticoTecnicoDe({
      solicitud, convocatoria, guia,
      diagnostico: {
        fecha_visita: "2026-11-20", registrado_el: "2026-11-21", tecnico: "Ing. Ruiz", zona_climatica: "TEMPLADA",
        tipo_vegetacion: "Pino", cobertura_arborea: "25", sobrevivencia: null, superficie_poligono: "6",
        superficies: [{ concepto: "BOSQUES_AGUA", nombre: "Bosques de agua", hectareas: "4" }], superficie_verificada: "4",
        plantas: { minimo_por_ha: 600, maximo_por_ha: 800, hectareas: "4", minimo: 2400, maximo: 3200 },
        respuestas: { SELECCION: { b: true } }, resultado: "NO_FACTIBLE", motivos: ["Cobertura mayor a 49%"], evidencias: [{}],
      },
    });
    const texto = JSON.stringify(doc);
    expect(doc.archivo).toBe("Diagnostico_tecnico_RHF-2026-0008.pdf");
    expect(texto).toContain("NO FACTIBLE");
    expect(texto).toContain("Cobertura mayor a 49%");
    expect(texto).toContain("2,400 a 3,200");
  });
  it("el acta de verificación dice el resultado y la segunda ministración", () => {
    const doc = actaVerificacionDe({
      solicitud: { ...solicitud, folioProyecto: "RHF-P-01" }, convocatoria,
      guia: { lista: [{ clave: "obligatoria", texto: "Hizo la actividad", fundamento: "RO 7.2" }], fecha_limite_actividades: "2026-09-30" },
      verificacion: {
        fecha_visita: "2026-10-05", tecnico: "Ing. Ruiz", superficie_contratada: "4", superficie_trabajada: "3.4",
        porcentaje: "85", respuestas: { obligatoria: true }, resultado: "AJUSTE", monto_final: "11900", segunda_ministracion: "2100",
        evidencias: [],
      },
    });
    const texto = JSON.stringify(doc);
    expect(doc.folio).toBe("RHF-P-01");
    expect(texto).toContain("Ajuste de superficie");
    expect(texto).toContain("Hizo la actividad (RO 7.2): Sí");
  });
});

describe("firma del acta de verificación (HU-5.2-01)", () => {
  it("sin marcar la firma no se guarda", () => {
    const errores = validarVerificacion({
      datos: { fechaVisita: "2026-11-30", tecnico: "Ing. Ruiz", superficieTrabajada: "4" },
      respuestas: {}, guia: { lista: [] }, hoy: "2026-12-01", conFotos: true,
    });
    expect(errores).toEqual({ firmo: "Marca la casilla para firmar el acta." });
  });
});
