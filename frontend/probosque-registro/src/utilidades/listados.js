// HU-2.5-01 · Consolidación y aprobación de listados.
// La Instancia Ejecutora arma el listado preliminar con las solicitudes dictaminadas y el Comité
// lo aprueba según la suficiencia presupuestal. Aquí solo están las cuentas; la pantalla es vistas/Listados.jsx.

export const RESULTADO = {
  APROBADA: "APROBADA", // alcanza el presupuesto
  ESPERA: "ESPERA", // cumple, pero ya no hay suficiencia presupuestal (lista de espera)
  SIN_MONTO: "SIN_MONTO", // falta capturar el monto del apoyo: todavía no se puede asignar
};

export const ETIQUETA_RESULTADO = {
  [RESULTADO.APROBADA]: "Aprobada",
  [RESULTADO.ESPERA]: "En espera",
  [RESULTADO.SIN_MONTO]: "Falta el monto",
};

const centavos = (monto) => Math.round(Number(monto) * 100);

// Las solicitudes se atienden conforme se fueron recibiendo (RO: "la dictaminación se realizará
// conforme se vayan recibiendo"): primero la fecha de registro, luego la hora exacta y, si no hay hora
// (solicitudes de antes de guardarla), el id, que también crece en el orden en que llegaron.
const instante = (s) => (s.recibidaEn ? new Date(s.recibidaEn).getTime() : Number.POSITIVE_INFINITY);
export function ordenCronologico(solicitudes) {
  return [...solicitudes].sort(
    (a, b) =>
      String(a.registradaEl).localeCompare(String(b.registradaEl)) ||
      (instante(a) === instante(b) ? 0 : instante(a) < instante(b) ? -1 : 1) ||
      a.id - b.id
  );
}

// Orden del listado preliminar. Si las solicitudes tienen puntaje del dictamen técnico (MFS y RHF),
// va primero el puntaje más alto y, si empatan, la que llegó antes por fecha y hora (RO MFS 8.1.1.3).
// Sin puntaje (los demás programas) queda el orden cronológico.
export function ordenPrioridad(solicitudes) {
  const puntaje = (s) => (s.puntajeTecnico === null || s.puntajeTecnico === undefined ? -1 : Number(s.puntajeTecnico));
  return ordenCronologico(solicitudes).sort((a, b) => puntaje(b) - puntaje(a)); // sort es estable: respeta la fecha
}

// Recorre la lista en orden y va restando del techo presupuestal.
//   solicitudes: [{ id, monto }] ya ordenadas. monto en pesos; 0 = apoyo en especie (solo planta).
//   techo: presupuesto autorizado en pesos.
// Cada solicitud que cabe en lo que queda se aprueba y descuenta su monto; la que no cabe pasa a
// lista de espera y se sigue con la siguiente, para no dejar presupuesto sin usar.
// Devuelve { filas: [{ ...solicitud, resultado, restante }], comprometido, disponible }.
export function asignarPresupuesto(solicitudes, techo) {
  let restante = Math.max(0, centavos(techo) || 0);
  const total = restante;
  const filas = solicitudes.map((solicitud) => {
    const sinMonto = solicitud.monto === "" || solicitud.monto === null || solicitud.monto === undefined;
    const monto = centavos(solicitud.monto);
    let resultado;
    if (sinMonto || Number.isNaN(monto) || monto < 0) resultado = RESULTADO.SIN_MONTO;
    else if (monto <= restante) {
      resultado = RESULTADO.APROBADA;
      restante -= monto;
    } else resultado = RESULTADO.ESPERA;
    return { ...solicitud, resultado, restante: restante / 100 };
  });
  return { filas, comprometido: (total - restante) / 100, disponible: restante / 100 };
}

// Folio de proyecto de las solicitudes aprobadas: PS-2026-P001, PS-2026-P002...
export const folioProyecto = (siglas, ejercicio, consecutivo) =>
  `${siglas}-${ejercicio}-P${String(consecutivo).padStart(3, "0")}`;

// ¿Por qué quedó antes? Compara cada fila con la anterior y explica el desempate.
// Devuelve el texto para la fila i del listado ya ordenado ("" si no empata con la anterior).
export function motivoDesempate(filas, i) {
  if (i === 0) return "";
  const a = filas[i - 1];
  const b = filas[i];
  const pa = a.puntajeTecnico ?? null;
  const pb = b.puntajeTecnico ?? null;
  if (pa !== pb) return "";
  return "Empata en puntaje con la anterior: va después porque su solicitud llegó más tarde.";
}
