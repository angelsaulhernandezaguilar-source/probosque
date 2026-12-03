import { ESTADOS, nombrePrograma } from "../datos/catalogos";
import { RESULTADO_FINAL, superficieSolicitada } from "./resultados";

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

// ---------- Vista del Comité: contratos de adhesión por enviar ----------

// Fecha de la primera vez que la solicitud pasó por ese estado (sale del historial de Django)
const fechaDeEstado = (solicitud, estado) => (solicitud.historial ?? []).find((h) => h.estado === estado)?.fecha ?? "";

// Último envío del contrato por correo ({ fecha, nota }) o null. Django lo anota con evento CONTRATO_ENVIADO.
export const envioDeContrato = (solicitud) =>
  [...(solicitud.historial ?? [])].reverse().find((h) => h.evento === "CONTRATO_ENVIADO") ?? null;

// Solicitudes que ya pueden recibir su contrato de adhesión. Deben cumplir las tres condiciones:
//   1) la ventanilla aceptó el expediente   → en el historial aparece EN_DICTAMEN
//   2) dictamen jurídico favorable          → estado JURIDICO_FAVORABLE
//   3) aprobada en el listado definitivo    → resultado APROBADA con folio de proyecto
// resultados: filas de resultadosDe(); devuelve cada fila con { solicitud, fechas, envio }.
export function listasParaContrato(resultados, solicitudes) {
  return resultados.flatMap((r) => {
    if (r.resultado !== RESULTADO_FINAL.APROBADA || !r.folioProyecto) return [];
    const solicitud = solicitudes.find((s) => s.id === r.id);
    if (!solicitud || solicitud.estado !== ESTADOS.JURIDICO_FAVORABLE) return [];
    const ventanilla = fechaDeEstado(solicitud, ESTADOS.EN_DICTAMEN);
    if (!ventanilla) return [];
    return [{
      ...r,
      solicitud,
      fechas: { ventanilla, dictamen: fechaDeEstado(solicitud, ESTADOS.JURIDICO_FAVORABLE), listado: r.fecha },
      envio: envioDeContrato(solicitud),
    }];
  });
}

// Datos del contrato que genera el Comité. Si la Unidad Jurídica ya lo trabajó en su pantalla
// (superficie aprobada y fundamento), se respetan; si no, se usan la superficie solicitada y el fundamento base.
export const contratoParaEnviar = (resultado, solicitud, guardado, hoy) => ({
  numero: numeroContrato(resultado.folioProyecto),
  superficie: guardado?.superficie ?? superficieSolicitada(solicitud) ?? "",
  fundamento: guardado?.fundamento ?? fundamentoPorOmision(resultado.programa, resultado.ejercicio),
  generadoEl: hoy,
});
