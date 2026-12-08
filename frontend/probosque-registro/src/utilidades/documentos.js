import { nombrePrograma } from "../datos/catalogos";
import { clausulasDe, clausulasDePrograma } from "../datos/clausulasContrato";
import { campoVisible, formularioDePrograma } from "../datos/camposFormulario";
import { apoyoDe, fechaLarga, pesos } from "./reglas";

// Documentos oficiales que genera el sistema: el acuse de recepción, el dictamen jurídico y el contrato.
// Cada función arma un "modelo" (título, secciones, firmas) con puro texto. Ese mismo modelo
// se dibuja en pantalla (componentes/DocumentoOficial.jsx) y se convierte en PDF (utilidades/pdf.js),
// así lo que se ve y lo que se descarga siempre dicen lo mismo.
//
// Modelo: { archivo, titulo, subtitulo, folio, fecha, secciones: [{ titulo, filas, lista, parrafos }], firmas, pie }

const nombreDe = (r, prefijo) =>
  (prefijo
    ? [r[`${prefijo}Nombres`], r[`${prefijo}PrimerApellido`], r[`${prefijo}SegundoApellido`]]
    : [r.nombres, r.apellidos, r.segundoApellido]
  )
    .filter(Boolean)
    .join(" ");

// La segunda persona beneficiaria: en núcleos agrarios es el secretario(a) o tesorero(a) elegido
export function segundaPersonaDe(r) {
  if (r.segundaPersonaCargo) {
    const prefijo = r.segundaPersonaCargo.startsWith("Secretario") ? "secretario" : "tesorero";
    return [nombreDe(r, prefijo), r.segundaPersonaCargo].filter(Boolean).join(" · ");
  }
  return nombreDe(r, "segundaPersona");
}

// Quita las filas sin valor para no imprimir renglones vacíos
// "2026-12-08T10:15:00-06:00" → "8 de diciembre de 2026, 10:15 h" (hora de la Ciudad de México)
export const fechaHora = (iso) =>
  iso
    ? new Date(iso).toLocaleString("es-MX", {
        timeZone: "America/Mexico_City", day: "numeric", month: "long", year: "numeric",
        hour: "2-digit", minute: "2-digit", hour12: false,
      }) + " h"
    : "";

const filas = (pares) => pares.filter(([, valor]) => valor !== undefined && valor !== null && valor !== "");

const seccionExpediente = (solicitud, convocatoria) => {
  const r = solicitud.respuestas;
  return [
    {
      titulo: "Persona solicitante",
      filas: filas([
        ["Nombre", nombreDe(r)],
        ["Tipo de persona", r.tipoPersona],
        ["Denominación o razón social", r.razonSocial],
        ["Segunda persona beneficiaria", segundaPersonaDe(r)],
        ["Correo para notificaciones", r.correo],
        ["Teléfono", r.telefono],
      ]),
    },
    {
      titulo: "Predio",
      filas: filas([
        ["Programa", convocatoria ? nombrePrograma(convocatoria.programa) : ""],
        ["Nombre del predio", r.Nombre_predio],
        ["Municipio", r.Municipio_predio],
        ["Población o localidad", r.Localidad_predio],
        ["Delegación Regional Forestal", r.delegacion],
        ["Polígono georreferenciado", solicitud.poligono ? "Cargado y validado" : "Sin polígono"],
      ]),
    },
  ];
};

// Documentos del expediente con la etiqueta del requisito: "2. CURP actualizada: curp.pdf"
function documentosPresentados(solicitud, campos) {
  const r = solicitud.respuestas;
  return campos
    .filter((campo) => campo.tipo === "file" && campoVisible(campo, r))
    .map((campo) => {
      const archivos = solicitud.documentos.filter((d) => d.tipo === campo.id).map((d) => d.nombre);
      return archivos.length ? `${campo.etiqueta}: ${archivos.join(", ")}` : null;
    })
    .filter(Boolean);
}

// ---------- Acuse de recepción (comprobante del FO-PB-501) ----------

export function acuseDe({ solicitud, convocatoria, campos }) {
  const r = solicitud.respuestas;
  const formato = formularioDePrograma(convocatoria?.programa)?.nombre ?? "Solicitud Única";
  return {
    archivo: `Acuse_${solicitud.folio}.pdf`,
    titulo: "Acuse de recepción de solicitud",
    subtitulo: `Comprobante de recepción de solicitud y documentos · ${formato}`,
    folio: solicitud.folio,
    fecha: fechaLarga(solicitud.registradaEl),
    secciones: [
      {
        titulo: "Solicitud",
        filas: filas([
          ["Folio", solicitud.folio],
          ["Fecha de recepción", fechaLarga(solicitud.registradaEl)],
          ["Tipo de trámite", r.esRefrendo === "Sí" ? "Refrendo" : "Solicitud nueva"],
          ["Folios de refrendo", r.esRefrendo === "Sí" ? r.foliosRefrendo : ""],
        ]),
      },
      ...seccionExpediente(solicitud, convocatoria),
      { titulo: "Documentación presentada", lista: documentosPresentados(solicitud, campos) },
      {
        titulo: "Plazos del trámite",
        parrafos: [
          `La Delegación Regional Forestal ${r.delegacion ?? ""} cotejará la documentación. Si falta algún ` +
            `documento se te avisará a más tardar el ${fechaLarga(solicitud.limiteAvisoFaltantes)} ` +
            "(10 días naturales) y tendrás 5 días hábiles para subsanar.",
          `Los dictámenes técnico y jurídico se liberarán a más tardar el ${fechaLarga(solicitud.fechaLimiteDictamen)} ` +
            "(45 días hábiles contados desde la recepción). Después la solicitud pasa al Comité, que aprueba " +
            "los listados según la suficiencia presupuestal.",
          "Consulta el avance en el portal, en “Mis solicitudes”, con este folio.",
        ],
      },
    ],
    pie: "Este acuse comprueba la recepción de la solicitud y sus documentos; no implica la aprobación del apoyo.",
  };
}

// ---------- Contrato de adhesión (HU-2.7-01) ----------

const moneda = (monto) => Number(monto).toLocaleString("es-MX", { style: "currency", currency: "MXN" });

// Lo que pide la segunda ministración en MFS (RO MFS, tabla de entregables del numeral 7.2).
// Las modalidades 1 a 10 son estudios técnicos (ETF) y de la 11 a la 15, certificación FSC.
function entregableMfs(conceptos = []) {
  const etf = "al presentar copia de la Bitácora para la autorización del Programa de Manejo";
  const fsc = "al presentar la solicitud de auditoría ante la entidad certificadora o el plan de auditoría";
  const pideEtf = conceptos.some((c) => c.numero <= 10);
  const pideFsc = conceptos.some((c) => c.numero >= 11);
  if (pideEtf && pideFsc) return `${etf} (estudios técnicos) y ${fsc} (certificación FSC)`;
  return pideFsc ? fsc : etf;
}

// Obligaciones que se transcriben en el contrato. Todas las RO las reúnen en el numeral 8.1.7;
// aquí van las que aplican a la ejecución del apoyo, y cada programa agrega las suyas.
// La persona beneficiaria las ve antes de firmar (componentes/FirmaContrato.jsx).
const OBLIGACIONES_PROPIAS = {
  guardabosques: [
    "Realizar los recorridos de vigilancia en el predio y entregar el reporte mensual de actividades; cada " +
      "ministración se paga previa entrega de los reportes mensuales (RO PEG 7.2.1).",
  ],
  plantaciones: [
    "Recoger la planta en el vivero dentro de los 30 días naturales del vale de salida (RO PS 8.1.7).",
  ],
  restauracion: [
    "Ejecutar las obras de restauración en la superficie contratada y dar aviso de término con el informe final " +
      "para la verificación en campo (RO RHF 10.1 t).",
  ],
};

export function obligacionesDe(programa) {
  const comunes = [
    "Suscribir en tiempo y forma este contrato, en apego a los tiempos establecidos en la Convocatoria.",
    "Cumplir con el clausulado de este contrato y realizar las actividades especificadas en él.",
    "Utilizar el recurso económico exclusivamente para los fines para los que fue otorgado.",
    "Aceptar y otorgar todas las facilidades al personal de PROBOSQUE para las visitas de verificación en campo.",
    "Reintegrar a la cuenta bancaria de PROBOSQUE los recursos recibidos y no aplicados, una vez que se le notifique.",
  ];
  if (programa !== "manejo-forestal") return [...comunes, ...(OBLIGACIONES_PROPIAS[programa] ?? [])];
  return [
    ...comunes,
    "Cuidar el desarrollo del proyecto hasta su finalización y cumplir las condiciones que dieron origen a su elegibilidad.",
    "Estudios Técnicos Forestales: presentar copia de la Bitácora para la autorización del Programa de Manejo " +
      "Forestal o, en su caso, del resolutivo respectivo.",
    "Certificación FSC: presentar la solicitud de auditoría o el plan de auditoría; en el mantenimiento, la " +
      "solicitud de la auditoría anual a la casa certificadora.",
  ];
}

// Plantilla automatizada: se llena con los datos del beneficiario, el monto aprobado por el Comité y lo que
// dicen las Reglas de Operación del programa.
//   resultado: fila aprobada del listado definitivo ({ folioProyecto, monto, ejercicio })
//   contrato: { numero, superficie, fundamento, generadoEl, validadoEl }
//   conValidacion: false en el contrato que se envía al beneficiario (no lleva el estado interno de Jurídico)
//   firma: firma electrónica de la persona beneficiaria ({ firmadoEn, firmante, huella }) si ya firmó
export function contratoDe({ solicitud, convocatoria, resultado, contrato, conValidacion = true, firma = null }) {
  const r = solicitud.respuestas;
  const claveProg = convocatoria?.programa ?? solicitud.programa;
  const programa = nombrePrograma(claveProg);
  const beneficiario = r.razonSocial || nombreDe(r);
  const monto = Number(resultado.monto) || 0;
  // Si el sistema calculó el monto con las RO (MFS en Django, Plantaciones en el navegador) se desglosan
  // las ministraciones; si no, solo se cita el numeral.
  const calculo = apoyoDe(solicitud);
  const conceptos = (calculo?.conceptos ?? []).map(
    (c) => `Modalidad ${c.numero} · ${c.modalidad}: ${moneda(c.monto)}`
  );
  const ministraciones =
    calculo && calculo.total === monto && calculo.primera != null
      ? [
          ["Primera ministración", `${moneda(calculo.primera)}, posterior a la firma de este contrato`],
          [
            "Segunda ministración",
            `${moneda(calculo.segunda)}, ${claveProg === "manejo-forestal" ? entregableMfs(calculo.conceptos) : "conforme a las Reglas de Operación"}`,
          ],
        ]
      : [];
  const segunda = segundaPersonaDe(r);
  // Restauración: cláusulas con los numerales de sus RO (datos/clausulasContrato.js). Los demás programas
  // conservan las cláusulas generales de abajo.
  const reglasRhf = claveProg === "restauracion" ? clausulasDePrograma(claveProg) : null;
  const clausulasRhf = reglasRhf && clausulasDe(claveProg, {
    beneficiario,
    predio: r.Nombre_predio ? `"${r.Nombre_predio}"` : "registrado en el expediente",
    superficie: contrato.superficie,
    monto,
    ejercicio: resultado.ejercicio,
  });

  return {
    archivo: `Contrato_${contrato.numero}.pdf`,
    titulo: "Contrato de adhesión",
    subtitulo: `Programa ${programa} · Ejercicio fiscal ${resultado.ejercicio}`,
    folio: contrato.numero,
    fecha: fechaLarga(contrato.generadoEl),
    secciones: [
      {
        titulo: "Contrato",
        filas: filas([
          ["Número de contrato", contrato.numero],
          ["Folio de proyecto", resultado.folioProyecto],
          ["Folio del expediente", solicitud.folio],
          ["Fecha de elaboración", fechaLarga(contrato.generadoEl)],
          conValidacion
            ? [
                "Validación jurídica",
                contrato.validadoEl
                  ? `Validado el ${fechaLarga(contrato.validadoEl)}: listo para formalización`
                  : "Pendiente de validación",
              ]
            : ["", ""],
        ]),
      },
      ...seccionExpediente(solicitud, convocatoria),
      {
        titulo: "Apoyo aprobado",
        filas: filas([
          ["Superficie aprobada", contrato.superficie ? `${contrato.superficie} ha` : ""],
          ["Monto del apoyo", monto > 0 ? moneda(monto) : "Apoyo en especie (sin recurso económico)"],
          ...ministraciones,
        ]),
        lista: conceptos,
      },
      { titulo: "Fundamento legal", parrafos: [contrato.fundamento] },
      {
        titulo: "Cláusulas",
        parrafos: clausulasRhf ?? [
          `PRIMERA. Objeto. PROBOSQUE otorga a ${beneficiario} el apoyo del programa ${programa} para el predio ` +
            `${r.Nombre_predio ? `"${r.Nombre_predio}"` : "registrado en el expediente"}, aprobado por el Comité en ` +
            "el listado definitivo, por la superficie y el monto señalados en este contrato.",
          "SEGUNDA. Entrega del apoyo. Los apoyos se cubren en su totalidad por el Gobierno del Estado de México, " +
            "a través de PROBOSQUE, y son gratuitos. Se entregan en las ministraciones señaladas, mediante " +
            "transferencia electrónica a la cuenta bancaria que la persona beneficiaria registre a su nombre, " +
            "sujetos a la disponibilidad presupuestal de PROBOSQUE.",
          "TERCERA. Obligaciones. La persona beneficiaria se obliga a cumplir las obligaciones del numeral 8.1.7 de " +
            "las Reglas de Operación, entre ellas las siguientes:",
          ...obligacionesDe(claveProg).map((texto, i) => `${String.fromCharCode(97 + i)}) ${texto}`),
          "CUARTA. Incumplimiento. El incumplimiento de las obligaciones da lugar a las sanciones, la cancelación " +
            "del apoyo y el reintegro de los recursos previstos en las Reglas de Operación.",
          `QUINTA. Vigencia. Este contrato está vigente durante el ejercicio fiscal ${resultado.ejercicio}, a partir ` +
            "de la fecha de su firma.",
        ],
      },
      ...(firma
        ? [
            {
              titulo: "Firma electrónica de la persona beneficiaria",
              filas: [
                ["Firmó", firma.firmante],
                ["Fecha y hora", fechaHora(firma.firmadoEn)],
                ["Huella SHA-256", firma.huella],
              ],
              parrafos: [
                "La persona beneficiaria aceptó los términos de este contrato en el portal de PROBOSQUE. La huella " +
                  "identifica el documento que firmó: si el PDF guardado cambia, la huella deja de coincidir.",
              ],
            },
          ]
        : []),
    ],
    firmas: [
      firma ? `Persona beneficiaria · firmado electrónicamente` : "Persona beneficiaria",
      ...(segunda ? [`Segunda persona beneficiaria · ${segunda}`] : []),
      reglasRhf ? reglasRhf.firmas.at(-1) : "PROBOSQUE · Instancia Ejecutora",
    ],
    pie: firma
      ? `Firmado electrónicamente · huella ${firma.huella.slice(0, 16)}…`
      : "Contrato generado con la plantilla automatizada del sistema. Adquiere validez con las firmas de formalización.",
  };
}

// ---------- Vale de salida de planta (HU-3.3-01) ----------

export function valePlantaDe({ solicitud, convocatoria, vale, concepto, plazo }) {
  return {
    archivo: `Vale_planta_${vale.numero}.pdf`,
    titulo: "Vale de salida de planta",
    subtitulo: "Acredita la donación de planta a la persona beneficiaria del programa",
    folio: vale.numero,
    fecha: fechaLarga(vale.emitidoEl),
    secciones: [
      {
        titulo: "Vale",
        filas: filas([
          ["Número de vale", vale.numero],
          ["Folio de proyecto", solicitud.folioProyecto],
          ["Fecha de emisión", fechaLarga(vale.emitidoEl)],
          ["Recoger a más tardar", `${fechaLarga(vale.fechaLimite)} (${plazo})`],
          ["Vivero", vale.vivero],
        ]),
      },
      {
        titulo: "Planta asignada",
        filas: filas([
          ["Concepto aprobado", concepto],
          ["Especies", vale.especies],
          ["Cantidad", `${Number(vale.cantidad).toLocaleString("es-MX")} plantas`],
        ]),
      },
      ...seccionExpediente(solicitud, convocatoria),
      {
        titulo: "Entrega",
        filas: filas([
          ["Carta compromiso", vale.cartaCompromisoNombre || "No se requirió"],
          ["Planta entregada el", vale.entregadoEl ? fechaLarga(vale.entregadoEl) : "Pendiente"],
        ]),
        parrafos: [
          "La persona beneficiaria debe recoger la planta en el vivero indicado dentro del plazo. Si el vale vence " +
            "sin que se recoja la planta, debe solicitar uno nuevo.",
        ],
      },
    ],
    firmas: ["Responsable de entrega de planta", "Persona beneficiaria"],
    pie: "Vale emitido conforme a las Reglas de Operación vigentes del programa.",
  };
}

// ---------- Dictamen jurídico (HU-2.4-01) ----------

export function dictamenDe({ solicitud, convocatoria, campos, dictamen, tablas = [] }) {
  const favorable = dictamen.resultado === "FAVORABLE";
  return {
    archivo: `Dictamen_juridico_${solicitud.folio}.pdf`,
    titulo: "Dictamen jurídico",
    subtitulo: "Unidad Jurídica, de Igualdad de Género y Erradicación de la Violencia",
    folio: solicitud.folio,
    fecha: fechaLarga(dictamen.fecha),
    secciones: [
      {
        titulo: "Expediente",
        filas: filas([
          ["Folio del expediente", solicitud.folio],
          ["Fecha de recepción", fechaLarga(solicitud.registradaEl)],
          ["Fecha del dictamen", fechaLarga(dictamen.fecha)],
        ]),
      },
      ...seccionExpediente(solicitud, convocatoria),
      { titulo: "Documentación legal revisada", lista: documentosPresentados(solicitud, campos) },
      // Restauración: requisitos legales contestados uno por uno (RO RHF 8.1.1.2 y 8.1.1.1)
      ...seccionesDeTablas(tablas, dictamen.evaluacion),
      {
        titulo: "Resultado",
        filas: [
          ["Dictamen", favorable ? "FAVORABLE (procedente)" : "DESFAVORABLE (no procedente)"],
          ["Fundamento", dictamen.observaciones || "Sin observaciones."],
        ],
        parrafos: [
          favorable
            ? "Revisadas las escrituras y la documentación legal del expediente, se determina que la solicitud " +
              "cumple los requisitos legales aplicables y puede continuar a la consolidación de listados."
            : "Revisadas las escrituras y la documentación legal del expediente, se determina que la solicitud " +
              "no cumple los requisitos legales aplicables, por lo que se integra al listado de no factibles.",
        ],
      },
    ],
    firmas: ["Unidad Jurídica, de Igualdad de Género y Erradicación de la Violencia"],
    pie: "Dictamen emitido conforme a las Reglas de Operación y la Convocatoria vigentes del programa.",
  };
}

// ---------- Restauración Hidrológico-Forestal ----------

const ha = (valor) =>
  valor === null || valor === undefined || valor === "" ? "" : `${Number(valor).toLocaleString("es-MX", { maximumFractionDigits: 2 })} ha`;
const pct = (valor) => (valor === null || valor === undefined || valor === "" ? "" : `${Number(valor)}%`);
const siNo = (valor) => (valor === true ? "Sí" : valor === false ? "No" : "Sin contestar");
const ZONA_CLIMATICA = { TEMPLADA: "Templada", CALIDA: "Cálida" };

// Cada tabla de criterios ({ clave, titulo, criterios: [{ numero, texto }] }) como una sección con
// "inciso) texto: Sí/No". respuestas = { SELECCION: { a: true } }
export function seccionesDeTablas(tablas, respuestas = {}) {
  return (tablas ?? []).map((t) => ({
    titulo: t.titulo,
    lista: t.criterios.map((c) => `${c.numero}) ${c.texto}: ${siNo(respuestas?.[t.clave]?.[c.numero])}`),
  }));
}

// HU-2.2-01 · Diagnóstico Técnico de la visita de campo (RO RHF glosario, 8.1.7 b y 10.1 c y f)
export function diagnosticoTecnicoDe({ solicitud, convocatoria, diagnostico, guia }) {
  const factible = diagnostico.resultado === "FACTIBLE";
  const plantas = diagnostico.plantas;
  return {
    archivo: `Diagnostico_tecnico_${solicitud.folio}.pdf`,
    titulo: "Diagnóstico Técnico",
    subtitulo: "Visita técnica al predio · Delegación Regional Forestal",
    folio: solicitud.folio,
    fecha: fechaLarga(diagnostico.fecha_visita),
    secciones: [
      {
        titulo: "Visita",
        filas: filas([
          ["Fecha de la visita", fechaLarga(diagnostico.fecha_visita)],
          ["Personal técnico", diagnostico.tecnico],
          ["Registrado en el sistema", fechaLarga(diagnostico.registrado_el)],
          ["Fotografías de evidencia", `${diagnostico.evidencias?.length ?? 0}`],
        ]),
      },
      ...seccionExpediente(solicitud, convocatoria),
      {
        titulo: "Condiciones del predio",
        filas: filas([
          ["Zona climática", ZONA_CLIMATICA[diagnostico.zona_climatica]],
          ["Tipo de vegetación", diagnostico.tipo_vegetacion],
          ["Cobertura arbórea", pct(diagnostico.cobertura_arborea)],
          ["Sobrevivencia de la reforestación (Preservación)", pct(diagnostico.sobrevivencia)],
          ["Superficie de la poligonal levantada en campo", ha(diagnostico.superficie_poligono)],
        ]),
      },
      {
        titulo: "Superficie verificada por concepto",
        filas: [
          ...(diagnostico.superficies ?? []).map((x) => [x.nombre, ha(x.hectareas)]),
          ["Total verificado", ha(diagnostico.superficie_verificada)],
        ],
      },
      ...(plantas
        ? [{
            titulo: "Planta (RO 10.1 s)",
            filas: [
              ["Plantas por hectárea", `${plantas.minimo_por_ha} a ${plantas.maximo_por_ha}`],
              ["Hectáreas que llevan planta", ha(plantas.hectareas)],
              ["Plantas a entregar", `${Number(plantas.minimo).toLocaleString("es-MX")} a ${Number(plantas.maximo).toLocaleString("es-MX")}`],
            ],
          }]
        : []),
      ...seccionesDeTablas(guia?.listas, diagnostico.respuestas),
      {
        titulo: "Resultado de campo",
        filas: [
          ["Resultado", factible ? "FACTIBLE" : "NO FACTIBLE"],
          ...(diagnostico.coincidencia != null ? [["Coincidencia con lo declarado", `${diagnostico.coincidencia}% del polígono`]] : []),
          ["Desviaciones", diagnostico.desviaciones || "Ninguna: lo verificado coincide con lo declarado."],
        ],
        lista: diagnostico.motivos ?? [],
        parrafos: [
          diagnostico.observaciones || "Sin observaciones.",
          factible
            ? "El predio cumple los criterios de selección que se verifican en campo. El expediente pasa al Área " +
              "Técnica para el dictamen técnico con la superficie verificada."
            : "El predio no cumple los criterios de selección indicados. El Área Técnica lo tomará en cuenta " +
              "para emitir el dictamen técnico desfavorable.",
        ],
      },
    ],
    firmas: ["Personal técnico de la Delegación Regional Forestal", "Persona solicitante o representante"],
    pie: "Diagnóstico elaborado conforme a las Reglas de Operación vigentes de Restauración Hidrológico-Forestal.",
  };
}

// HU-2.3-01 · Dictamen técnico de Restauración con las listas de selección y priorización
export function dictamenTecnicoRhfDe({ solicitud, convocatoria, dictamen, tablas, diagnostico, apoyo }) {
  const favorable = dictamen.resultado === "FAVORABLE";
  return {
    archivo: `Dictamen_tecnico_${solicitud.folio}.pdf`,
    titulo: "Dictamen técnico",
    subtitulo: "Área Técnica del Programa · Restauración Hidrológico-Forestal",
    folio: solicitud.folio,
    fecha: fechaLarga(dictamen.fecha),
    secciones: [
      {
        titulo: "Expediente",
        filas: filas([
          ["Folio del expediente", solicitud.folio],
          ["Fecha de recepción", fechaLarga(solicitud.registradaEl)],
          ["Fecha del dictamen", fechaLarga(dictamen.fecha)],
          ["Diagnóstico Técnico (visita)", diagnostico ? fechaLarga(diagnostico.fecha_visita) : ""],
          ["Superficie verificada", diagnostico ? ha(diagnostico.superficie_verificada) : ""],
          ["Sobreposición con otras solicitudes", (dictamen.sobreposiciones ?? []).join(", ") || "Ninguna"],
          ["Apoyo con la superficie verificada", apoyo ? pesos(apoyo.total) : ""],
        ]),
      },
      ...seccionExpediente(solicitud, convocatoria),
      ...seccionesDeTablas(tablas, dictamen.evaluacion),
      {
        titulo: "Resultado",
        filas: filas([
          ["Dictamen", favorable ? "FAVORABLE (procedente)" : "DESFAVORABLE (no procedente)"],
          ["Criterios de priorización cumplidos", dictamen.puntaje !== null && dictamen.puntaje !== undefined ? `${dictamen.puntaje}%` : ""],
          ["Opinión técnica", dictamen.observaciones || "Sin observaciones."],
        ]),
        parrafos: [
          favorable
            ? "El predio cumple todos los criterios de selección (RO 8.1.1.1). El porcentaje de priorización " +
              "(RO 8.1.2) ordena la solicitud en el listado que revisa el Comité."
            : "El predio no cumple uno o más criterios de selección obligatorios (RO 8.1.1.1), por lo que la " +
              "solicitud se integra al listado de no factibles.",
        ],
      },
    ],
    firmas: ["Área Técnica del Programa"],
    pie: "Dictamen emitido conforme a las Reglas de Operación vigentes de Restauración Hidrológico-Forestal.",
  };
}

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
    ],
    firmas: ["Personal técnico de la Delegación Regional Forestal", "Persona beneficiaria"],
    pie: "Acta levantada conforme a las Reglas de Operación vigentes de Restauración Hidrológico-Forestal.",
  };
}

// ---------- Pagos (HU-4.1-02 y HU-4.1-03) ----------
// El sistema arma estos documentos con lo que ya está en el expediente: ya no hay que redactarlos
// ni escanearlos aparte. Se suben como soporte igual que si fueran un PDF escaneado.

const filasMinistracion = (m, solicitud, convocatoria) =>
  filas([
    ["Folio de proyecto", m.folioProyecto],
    ["Folio de la solicitud", m.folio],
    ["Programa", nombrePrograma(convocatoria?.programa ?? solicitud?.programa ?? "")],
    ["Ministración", `${m.numero} · ${m.esquema}`],
    ["Monto", pesos(m.monto)],
  ]);

const filasCuenta = (cuenta) =>
  cuenta
    ? filas([
        ["Titular", cuenta.titular],
        ["Banco", cuenta.banco || "Sin capturar"],
        ["CLABE", cuenta.clabe],
      ])
    : [["Cuenta bancaria", "Sin datos bancarios: pago con cheque"]];

// Solicitud de cheque o de transferencia: la firma Servicios Ambientales y la turna a Finanzas
export function solicitudChequeDe({ ministracion: m, solicitud, convocatoria, cuenta, nombre, hoy }) {
  return {
    archivo: `Solicitud_cheque_${m.folioProyecto}_M${m.numero}.pdf`,
    titulo: "Solicitud de cheque o de transferencia",
    subtitulo: "Departamento de Servicios Ambientales · Dirección de Administración y Finanzas",
    folio: m.folioProyecto,
    fecha: fechaLarga(hoy),
    secciones: [
      { titulo: "Ministración", filas: filasMinistracion(m, solicitud, convocatoria) },
      { titulo: "Persona beneficiaria", filas: filas([["Nombre", nombre]]) },
      { titulo: "Datos para el pago", filas: filasCuenta(cuenta) },
      {
        titulo: "Solicitud",
        parrafos: [
          `Se solicita a la Dirección de Administración, Finanzas y de Gestión Documental emitir el pago de la ` +
            `ministración ${m.numero} por ${pesos(m.monto)} a favor de ${nombre}, conforme al contrato formalizado ` +
            "y a las Reglas de Operación vigentes del programa.",
        ],
      },
    ],
    firmas: ["Departamento de Servicios Ambientales", "Visto bueno de la Instancia Ejecutora"],
    pie: "Documento generado por el sistema con los datos del expediente.",
  };
}

// Recibo de la ministración: lo firma la persona beneficiaria al recibir el apoyo
export function reciboMinistracionDe({ ministracion: m, solicitud, convocatoria, nombre, hoy }) {
  return {
    archivo: `Recibo_${m.folioProyecto}_M${m.numero}.pdf`,
    titulo: "Recibo de apoyo",
    subtitulo: "Ministración del apoyo económico del programa",
    folio: m.folioProyecto,
    fecha: fechaLarga(hoy),
    secciones: [
      { titulo: "Ministración", filas: filasMinistracion(m, solicitud, convocatoria) },
      {
        titulo: "Recibí",
        parrafos: [
          `Recibí de la Protectora de Bosques del Estado de México la cantidad de ${pesos(m.monto)} ` +
            `correspondiente a la ministración ${m.numero} del apoyo del programa ` +
            `${nombrePrograma(convocatoria?.programa ?? "")}, folio ${m.folioProyecto}.`,
        ],
      },
    ],
    firmas: [nombre || "Persona beneficiaria"],
    pie: "Recibo generado por el sistema; se firma al recibir el pago.",
  };
}

// Comprobante del pago: Finanzas solo captura la forma, la referencia y la fecha; el PDF lo arma el sistema
export function comprobantePagoDe({ ministracion: m, solicitud, convocatoria, cuenta, nombre, pago }) {
  const transferencia = pago.formaPago === "TRANSFERENCIA";
  return {
    archivo: `Comprobante_pago_${m.folioProyecto}_M${m.numero}.pdf`,
    titulo: transferencia ? "Comprobante de depósito por transferencia" : "Comprobante de pago con cheque",
    subtitulo: "Dirección de Administración, Finanzas y de Gestión Documental",
    folio: m.folioProyecto,
    fecha: fechaLarga(pago.pagadaEl),
    secciones: [
      { titulo: "Ministración", filas: filasMinistracion(m, solicitud, convocatoria) },
      {
        titulo: "Operación",
        filas: filas([
          ["Forma de pago", transferencia ? "Depósito por transferencia" : "Cheque"],
          [transferencia ? "Clave de rastreo" : "Número de cheque", pago.referencia],
          ["Importe", pesos(pago.importe)],
          ["Fecha del pago", fechaLarga(pago.pagadaEl)],
        ]),
      },
      { titulo: "Persona beneficiaria", filas: [["Nombre", nombre], ...(transferencia ? filasCuenta(cuenta) : [])] },
    ],
    firmas: ["Dirección de Administración, Finanzas y de Gestión Documental"],
    pie: "Comprobante generado por el sistema con los datos de la operación registrada.",
  };
}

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
export function reporteCumplimientoDe({ solicitud, tipo, periodoTexto, actividades, recorridos, superficie, incidencias, hoy }) {
  const final = tipo === "FINAL";
  const nombre = [solicitud?.nombres, solicitud?.apellidos, solicitud?.segundoApellido].filter(Boolean).join(" ");
  return {
    archivo: `${final ? "Informe_final" : "Reporte"}_${solicitud?.folio ?? "solicitud"}${final ? "" : `_${periodoTexto.replaceAll(" ", "_")}`}.pdf`,
    titulo: final ? "Informe final de actividades" : "Reporte mensual de actividades",
    subtitulo: final ? "Cumplimiento de las obligaciones del contrato" : `Periodo: ${periodoTexto}`,
    folio: solicitud?.folioProyecto || solicitud?.folio,
    fecha: fechaLarga(hoy),
    secciones: [
      {
        titulo: "Persona beneficiaria",
        filas: filas([
          ["Nombre", nombre],
          ["Folio de la solicitud", solicitud?.folio],
          ["Folio de proyecto", solicitud?.folioProyecto],
          ["Municipio", solicitud?.municipio],
        ]),
      },
      {
        titulo: "Lo que se hizo",
        filas: filas([
          ["Recorridos o días de trabajo", recorridos ? String(recorridos) : ""],
          ["Superficie atendida", superficie ? `${superficie} ha` : ""],
        ]),
        parrafos: [actividades],
      },
      ...(incidencias?.trim()
        ? [{ titulo: "Incidencias o problemas encontrados", parrafos: [incidencias] }]
        : []),
    ],
    firmas: [nombre || "Persona beneficiaria"],
    pie: "Reporte generado por el sistema con lo que capturó la persona beneficiaria. Las fotos van como soportes.",
  };
}

// HU-5.4-01 · Certificado de graduación: plantilla fija que se llena con el cierre del expediente
// (persona beneficiaria, programa, folio y acuerdo). Solo existe para expedientes cerrados (RO 8.2).
export function certificadoGraduacionDe(cierre) {
  return {
    archivo: `Certificado_graduacion_${cierre.folioProyecto}.pdf`,
    titulo: "Certificado de graduación",
    subtitulo: cierre.programa,
    folio: cierre.folioProyecto,
    fecha: fechaLarga(cierre.cerradoEl),
    secciones: [
      {
        titulo: "Se otorga a",
        parrafos: [
          `${cierre.nombre}, persona beneficiaria del programa ${cierre.programa} con folio de proyecto ` +
            `${cierre.folioProyecto}, por haber concluido satisfactoriamente las actividades comprometidas en su ` +
            `contrato de adhesión, conforme al acuerdo ${cierre.acuerdo} del Comité de Admisión y Seguimiento ` +
            `(RO 8.2, graduación de las personas beneficiarias).`,
        ],
      },
    ],
    firmas: ["Presidencia del Comité", "Instancia Ejecutora"],
    pie: "Certificado generado por el sistema a partir del cierre del expediente.",
  };
}
