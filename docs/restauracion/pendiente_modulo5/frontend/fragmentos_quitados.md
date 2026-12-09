# Fragmentos del frontend que se quitaron (volver a ponerlos sobre el módulo 5)

Ruta base: `frontend/probosque-registro/src/`. Cada bloque dice de qué archivo salió.

## `App.jsx`

```jsx
import VerificacionFinal from "./paginas/VerificacionFinal";
```

## `App.jsx`

```jsx
import CierreExpedientes from "./paginas/CierreExpedientes";
```

## `App.jsx`

```jsx
    // Restauración con informe final entregado y sin acta de verificación (HU-5.2-01)
    "/verificacion-final": solicitudes.filter(
      (s) => s.programa === "restauracion" && s.delegacion === usuario?.delegacion &&
        (s.historial ?? []).some((h) => h.evento === "REPORTE_ENVIADO" && h.nota?.includes("final")) &&
        veces(s, "VERIFICACION_FINAL") === 0
    ).length,
```

## `App.jsx`

```jsx
              <Route path="/cierre" element={<Protegida roles={[PRESIDENTE]}><CierreExpedientes /></Protegida>} />
```

## `App.jsx`

```jsx
              <Route path="/verificacion-final" element={<Protegida roles={[DELEGACION]}><VerificacionFinal /></Protegida>} />
```

## `datos/usuarios.js`

```jsx
  { a: "/verificacion-final", texto: "Verificación final", roles: [ROLES.DELEGACION] }, // HU-5.2-01 (RHF): la hace la Delegación Regional
```

## `datos/usuarios.js`

```jsx
  { a: "/cierre", texto: "Cierre", roles: [ROLES.PRESIDENTE] }, // HU-5.1-01 cierre e informes · HU-5.3-01 padrón
```

## `estado/Almacen.jsx`

```jsx
const cierreDesdeApi = (c) => ({
  solicitud: c.solicitud, folio: c.folio, folioProyecto: c.folio_proyecto, nombre: c.nombre, programa: c.programa,
  cerradoEl: c.cerrado_el, acuerdo: c.acuerdo,
  informe: c.informe && {
    montoAprobado: c.informe.monto_aprobado, totalPagado: c.informe.total_pagado,
    ministracionesPagadas: c.informe.ministraciones_pagadas, reportes: c.informe.reportes,
    inspecciones: c.informe.inspecciones, porcentajeVerificado: c.informe.porcentaje_verificado,
    formalizadoEl: c.informe.formalizado_el,
  },
});
```

## `estado/Almacen.jsx`

```jsx
    async leerCierres() {
      return (await pedir("/cierres/")).map(cierreDesdeApi);
    },
    async leerPendientesDeCierre() {
      return (await pedir("/cierres/pendientes/")).map((p) => ({ ...cierreDesdeApi(p), bloqueo: p.bloqueo }));
    },
    async cerrarExpediente(solicitud, acuerdo) {
      const r = await pedir("/cierres/cerrar/", { metodo: "POST", datos: { solicitud, acuerdo } });
      actualizar(await pedir(`/solicitudes/${solicitud}/`)); // el cierre queda en el historial
      return r;
    },
    async leerEstadisticas() {
      return (await pedir("/cierres/estadisticas/")).map((e) => ({
        programa: e.programa, clave: e.clave, solicitudes: e.solicitudes, porEstado: e.por_estado,
        beneficiarias: e.beneficiarias, montoAprobado: e.monto_aprobado, montoPagado: e.monto_pagado, cerrados: e.cerrados,
      }));
    },
    urlPadron: `${API_URL}/cierres/padron/`,
```

## `estado/Almacen.jsx`

```jsx
    // Técnico de campo · HU-5.2-01: verificación técnica final
    async verificacionDe(id) {
      const [guia, registradas] = await Promise.all([
        pedir(`/verificaciones-finales/guia/?solicitud=${id}`),
        pedir(`/verificaciones-finales/?solicitud=${id}`),
      ]);
      return { guia, verificacion: registradas[0] ?? null };
    },
    async leerVerificaciones() {
      return pedir("/verificaciones-finales/");
    },
    // datos: { fechaVisita, tecnico, superficieTrabajada, plantasEstablecidas, sobrevivencia, respuestas, observaciones, fotos }
    async registrarVerificacion(id, d) {
      const datos = new FormData();
      datos.append("solicitud", id);
      datos.append("fecha_visita", d.fechaVisita);
      datos.append("tecnico", d.tecnico);
      datos.append("superficie_trabajada", d.superficieTrabajada);
      datos.append("firmo", d.firmo ? "true" : "false"); // HU-5.2-01: firma del acta
      if (d.plantasEstablecidas !== "" && d.plantasEstablecidas != null) datos.append("plantas_establecidas", d.plantasEstablecidas);
      if (d.sobrevivencia !== "" && d.sobrevivencia != null) datos.append("sobrevivencia", d.sobrevivencia);
      datos.append("respuestas", JSON.stringify(d.respuestas));
      datos.append("observaciones", d.observaciones ?? "");
      for (const foto of d.fotos ?? []) datos.append("fotos", foto);
      const verificacion = await pedir("/verificaciones-finales/registrar/", { metodo: "POST", datos });
      actualizar(await pedir(`/solicitudes/${id}/`));
      return verificacion;
    },
```

## `utilidades/documentos.js`

```jsx
const RESULTADO_VERIFICACION = {
  CONCLUIDO: "Concluido: trabajó toda la superficie contratada",
  AJUSTE: "Ajuste de superficie: el apoyo se paga por lo trabajado",
  INCUMPLIMIENTO: "Incumplimiento: no se paga la segunda ministración",
};

// HU-5.2-01 · Acta de verificación de conclusión (RO RHF 10.1 t y u, 8.1.9 c num. 4)
export function actaVerificacionDe({ solicitud, convocatoria, verificacion, guia }) {
  return {
    archivo: `Acta_verificacion_${solicitud.folio}.pdf`,
    titulo: "Acta de verificación de conclusión",
    subtitulo: "Verificación técnica final en campo · Delegación Regional Forestal",
    folio: solicitud.folioProyecto || solicitud.folio,
    fecha: fechaLarga(verificacion.fecha_visita),
    secciones: [
      {
        titulo: "Visita",
        filas: filas([
          ["Fecha de la visita", fechaLarga(verificacion.fecha_visita)],
          ["Personal técnico", verificacion.tecnico],
          ["Término de actividades (RO 10.1 t)", guia ? fechaLarga(guia.fecha_limite_actividades) : ""],
          ["Fotografías de evidencia", `${verificacion.evidencias?.length ?? 0}`],
        ]),
      },
      ...seccionExpediente(solicitud, convocatoria),
      {
        titulo: "Superficie",
        filas: filas([
          ["Superficie contratada", ha(verificacion.superficie_contratada)],
          ["Superficie trabajada", ha(verificacion.superficie_trabajada)],
          ["Porcentaje realizado", pct(verificacion.porcentaje)],
          ["Plantas establecidas", verificacion.plantas_establecidas ?? ""],
          ["Sobrevivencia", pct(verificacion.sobrevivencia)],
        ]),
      },
      {
        titulo: "Lista de verificación",
        lista: (guia?.lista ?? []).map((c) => `${c.texto} (${c.fundamento}): ${siNo(verificacion.respuestas?.[c.clave])}`),
      },
      {
        titulo: "Resultado",
        filas: [
          ["Resultado", RESULTADO_VERIFICACION[verificacion.resultado] ?? verificacion.resultado_texto],
          ["Apoyo final", pesos(verificacion.monto_final)],
          ["Segunda ministración", pesos(verificacion.segunda_ministracion)],
        ],
        parrafos: [
          verificacion.observaciones || "Sin observaciones.",
          "No se aceptan ajustes de superficie menores al 70% de lo contratado (RO 8.1.9 c num. 4). Con un " +
            "ajuste, el apoyo se recalcula con la superficie trabajada y la diferencia se descuenta de la segunda ministración.",
        ],
      },
      ...(verificacion.huella
        ? [{
            titulo: "Firma electrónica del personal técnico",
            filas: [
              ["Firmó", verificacion.tecnico],
              ["Fecha y hora", fechaHora(verificacion.firmada_en)],
              ["Huella SHA-256", verificacion.huella],
            ],
            parrafos: ["La huella se calcula con los datos de la visita y el resultado: si alguno cambia, deja de coincidir."],
          }]
        : []),
    ],
    firmas: ["Personal técnico de la Delegación Regional Forestal", "Persona beneficiaria"],
    pie: "Acta levantada conforme a las Reglas de Operación vigentes de Restauración Hidrológico-Forestal.",
  };
}
```

## `utilidades/documentos.js`

```jsx
// ---------- Cierre del expediente e informe final (HU-5.1-01) ----------
// cierre: { folio, folioProyecto, nombre, programa, cerradoEl, acuerdo, informe }
export function informeFinalDe(cierre) {
  const i = cierre.informe ?? {};
  return {
    archivo: `Informe_final_${cierre.folioProyecto}.pdf`,
    titulo: "Informe final y cierre del expediente",
    subtitulo: `${cierre.programa} · Comité de Admisión y Seguimiento`,
    folio: cierre.folioProyecto,
    fecha: fechaLarga(cierre.cerradoEl),
    secciones: [
      {
        titulo: "Expediente",
        filas: filas([
          ["Folio de proyecto", cierre.folioProyecto],
          ["Folio de la solicitud", cierre.folio],
          ["Persona beneficiaria", cierre.nombre],
          ["Programa", cierre.programa],
          ["Contrato formalizado el", fechaLarga(i.formalizadoEl)],
        ]),
      },
      {
        titulo: "Resultados",
        filas: filas([
          ["Monto aprobado", pesos(Number(i.montoAprobado ?? 0))],
          ["Monto pagado", pesos(Number(i.totalPagado ?? 0))],
          ["Ministraciones pagadas", String(i.ministracionesPagadas ?? 0)],
          ["Reportes de cumplimiento entregados", String(i.reportes ?? 0)],
          ["Inspecciones registradas", String(i.inspecciones ?? 0)],
          ["Avance verificado en campo", i.porcentajeVerificado != null ? `${i.porcentajeVerificado}%` : ""],
        ]),
      },
      {
        titulo: "Acuerdo de cierre",
        parrafos: [
          `El Comité de Admisión y Seguimiento da por concluido el apoyo, conforme al acuerdo ${cierre.acuerdo}, ` +
            "una vez que la persona beneficiaria cumplió con las actividades comprometidas en el contrato de adhesión " +
            "(RO 8.2, graduación de las personas beneficiarias). Sus datos se integran al Padrón de personas beneficiarias.",
        ],
      },
    ],
    firmas: ["Presidencia del Comité", "Secretaría Técnica del Comité"],
    pie: "Informe generado por el sistema con los datos del expediente al momento del cierre.",
  };
}

// Formato simple del reporte de cumplimiento (HU-3.1-01): la persona beneficiaria llena unos cuantos campos
// en la pantalla y el sistema arma el PDF. Ya no necesita descargar, llenar y escanear un formato.
```

## `utilidades/restauracion.js`

```jsx
// HU-5.2-01 · Resultado que calculará Django con la superficie trabajada (RO RHF 8.1.9 c num. 4 y 10.1 u):
// menos de 70% o un "No" en la lista → incumplimiento; 100% → concluido; si no → ajuste proporcional.
// Regresa { porcentaje, resultado, montoFinal } o null si aún no hay datos.
export function resultadoVerificacion({ superficieTrabajada, superficieContratada, montoAprobado, respuestas, lista, minimo = 70 }) {
  const trabajada = numero(superficieTrabajada);
  const contratada = Number(superficieContratada);
  if (trabajada === null || !contratada) return null;
  const porcentaje = Math.round((trabajada * 10000) / contratada) / 100;
  const total = Number(montoAprobado) || 0;
  const fallaLista = (lista ?? []).some((c) => respuestas?.[c.clave] === false);
  if (porcentaje < Number(minimo) || fallaLista) {
    return { porcentaje, resultado: "INCUMPLIMIENTO", montoFinal: Math.round(total * 70) / 100 };
  }
  if (porcentaje >= 100) return { porcentaje, resultado: "CONCLUIDO", montoFinal: total };
  return { porcentaje, resultado: "AJUSTE", montoFinal: Math.round(total * porcentaje) / 100 };
}
```

## `utilidades/restauracion.js`

```jsx
// HU-5.2-01 · Devuelve { campo: mensaje }; vacío = todo bien
export function validarVerificacion({ datos, respuestas, guia, hoy, firmadoEl, conFotos }) {
  const errores = {};
  if (!datos.fechaVisita) errores.fechaVisita = "Captura la fecha de la visita.";
  else if (datos.fechaVisita > hoy) errores.fechaVisita = "La fecha de la visita no puede ser posterior a hoy.";
  else if (firmadoEl && datos.fechaVisita < firmadoEl) {
    errores.fechaVisita = "La visita no puede ser anterior a la firma del contrato.";
  }
  if (vacio(datos.tecnico)) errores.tecnico = "Escribe el nombre de la persona técnica que hizo la visita.";
  const trabajada = numero(datos.superficieTrabajada);
  if (trabajada === null) errores.superficieTrabajada = "Captura las hectáreas trabajadas.";
  else if (trabajada < 0) errores.superficieTrabajada = "Las hectáreas no pueden ser negativas.";
  else if (guia?.superficie_contratada && trabajada > Number(guia.superficie_contratada)) {
    errores.superficieTrabajada = `No puede pasar de la superficie del contrato (${guia.superficie_contratada} ha).`;
  }
  const sobrevivencia = numero(datos.sobrevivencia);
  if (sobrevivencia !== null && (sobrevivencia < 0 || sobrevivencia > 100)) errores.sobrevivencia = "Es un porcentaje entre 0 y 100.";
  const faltan = (guia?.lista ?? []).filter((c) => typeof respuestas?.[c.clave] !== "boolean");
  if (faltan.length) errores.respuestas = `Contesta Sí o No en toda la lista de verificación (faltan ${faltan.length}).`;
  if (!conFotos) errores.fotos = "Adjunta al menos una fotografía de la verificación como evidencia.";
  if (!datos.firmo) errores.firmo = "Marca la casilla para firmar el acta.";
  return errores;
}
```

## `paginas/Documento.jsx` (documento tipo "verificacion")

```jsx
import { actaVerificacionDe, acuseDe,
//   "verificacion"     acta de verificación de conclusión (Restauración, HU-5.2-01)
  verificacion: "verificación final",
, verificacion: "/verificacion-final" };
  else if (dictamen && tipo === "verificacion") documento = actaVerificacionDe({ solicitud, convocatoria, ...dictamen });
  if (tipo === "verificacion") {
    const { guia, verificacion } = await almacen.verificacionDe(id);
    return verificacion && { guia, verificacion };
  }
```

## `utilidades/restauracion.test.js` (pruebas de la verificación final)

```jsx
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

describe("firma del acta de verificación (HU-5.2-01)", () => {
  it("sin marcar la firma no se guarda", () => {
    const errores = validarVerificacion({
      datos: { fechaVisita: "2026-11-30", tecnico: "Ing. Ruiz", superficieTrabajada: "4" },
      respuestas: {}, guia: { lista: [] }, hoy: "2026-12-01", conFotos: true,
    });
    expect(errores).toEqual({ firmo: "Marca la casilla para firmar el acta." });
  });
});
```

## `paginas/Expediente.jsx` (verificación final y cierre en el expediente)

Además: la pestaña se llamaba "Historial y cierre" y el contador de Seguimiento sumaba `(e?.verificacion ? 1 : 0)`.

```jsx
      almacen.verificacionDe(id),
      almacen.leerCierres(),
        verificacion: valor(6, {})?.verificacion ?? null,
        cierre: valor(7, []).find((c) => c.solicitud === id) ?? null,
 + (e?.bitacora.inspecciones.length ?? 0) + (e?.verificacion ? 1 : 0),
          {e.verificacion && (
            <>
              <h2 className="app-subtitulo">Verificación técnica final</h2>
              <p>
                Visita del {fechaLarga(e.verificacion.fecha_visita)} · {e.verificacion.resultado_texto} ·{" "}
                {e.verificacion.porcentaje}% de lo contratado ·{" "}
                <Link to={`/documento/verificacion/${solicitud.folio}`}>ver en PDF</Link>
              </p>
              {e.verificacion.observaciones && <p>Desviaciones u observaciones: {e.verificacion.observaciones}</p>}
            </>
          )}
          {e?.cierre && (
            <p className="app-aviso">Expediente cerrado el {fechaLarga(e.cierre.cerradoEl)} con el acuerdo {e.cierre.acuerdo}.</p>
          )}
```
