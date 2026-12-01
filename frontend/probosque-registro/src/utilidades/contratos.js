import { nombrePrograma } from "../datos/catalogos";

// HU-2.7-01 · Estructuración y validación de contratos (Unidad Jurídica).
// Aquí solo están las reglas; la pantalla es paginas/Contratos.jsx y el texto del contrato
// (la plantilla) está en utilidades/documentos.js → contratoDe().

export const ESTADO_CONTRATO = {
  POR_GENERAR: "POR_GENERAR", // solicitud aprobada, todavía sin contrato
  GENERADO: "GENERADO", // contrato generado con la plantilla, falta validarlo
  VALIDADO: "VALIDADO", // validado por la Unidad Jurídica: listo para formalización (HU-2.8-01)
};

export const ETIQUETA_CONTRATO = {
  [ESTADO_CONTRATO.POR_GENERAR]: "Por generar",
  [ESTADO_CONTRATO.GENERADO]: "Generado, por validar",
  [ESTADO_CONTRATO.VALIDADO]: "Validado",
};

export const TONO_CONTRATO = {
  [ESTADO_CONTRATO.POR_GENERAR]: "app-etiqueta--cerrada",
  [ESTADO_CONTRATO.GENERADO]: "app-etiqueta--alerta",
};

export function estadoContrato(contrato) {
  if (contrato?.validadoEl) return ESTADO_CONTRATO.VALIDADO;
  if (contrato?.generadoEl) return ESTADO_CONTRATO.GENERADO;
  return ESTADO_CONTRATO.POR_GENERAR;
}

// Número de contrato: sale del folio de proyecto que asignó el Comité. PS-2026-P001 → CA-PS-2026-P001
export const numeroContrato = (folioProyecto) => `CA-${folioProyecto}`;

// Texto inicial del fundamento legal. La Unidad Jurídica lo completa con los numerales que apliquen.
export const fundamentoPorOmision = (programa, ejercicio) =>
  `Reglas de Operación del programa ${nombrePrograma(programa)} para el ejercicio fiscal ${ejercicio} y su ` +
  "Convocatoria vigente, en lo relativo a la formalización del apoyo mediante contrato de adhesión.";

// Revisa los datos que captura la Unidad Jurídica. Devuelve { campo: mensaje }; vacío = todo bien.
//   superficieMaxima: la superficie solicitada (ha). No se puede aprobar más de lo que se pidió.
export function validarContrato({ superficie, fundamento }, superficieMaxima = null) {
  const errores = {};
  const ha = Number(superficie);
  if (superficie === "" || superficie === null || superficie === undefined || Number.isNaN(ha) || ha <= 0) {
    errores.superficie = "Captura la superficie aprobada en hectáreas (mayor que cero).";
  } else if (superficieMaxima && ha > superficieMaxima) {
    errores.superficie = `La superficie aprobada no puede ser mayor que la solicitada (${superficieMaxima} ha).`;
  }
  if (!String(fundamento ?? "").trim()) {
    errores.fundamento = "Escribe el fundamento legal aplicable.";
  }
  return errores;
}
