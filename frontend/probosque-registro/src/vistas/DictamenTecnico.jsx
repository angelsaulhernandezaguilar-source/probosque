import { useRef, useState } from "react";
import MapaPredio from "../componentes/MapaPredio";
import MedirArea from "../componentes/MedirArea";
import { mostrarEnCelular } from "../utilidades/pantalla";
import { GrupoExpedientes } from "./RecepcionSolicitudes";
import "./PanelSolicitudes.css";
import "./DictamenTecnico.css";

// HU-2.3-01 · Emisión del dictamen técnico (Área Técnica del Programa). Por ahora solo Manejo Forestal Sustentable.
// RO MFS 8.1.1.3 inciso a): se revisa el polígono (superficie total y arbolada, superficie mínima,
// sobreposiciones con otros predios) y se califica con la tabla de criterios (Sí / No = puntos).
//
// Props:
//   solicitudes → pendientes de dictamen técnico     emitidos → ya tienen dictamen técnico
//     cada una: { id, folio, nombre, programa, etiquetaEstado, tono, estadoLargo, poligono, plazo,
//                 pidio: [[etiqueta, valor]], documentos: [{ id, nombre, url }], dictamenTecnico }
//   cargarEvaluacion(id) → promesa con { superficie_total, superficie_minima, sobreposiciones, tablas... }
//   onEmitir(id, { favorable, superficieArbolada, evaluacion, observaciones }) → promesa

// Puntos de una tabla con las respuestas actuales (la misma cuenta que hace Django; la de Django es la que vale)
function puntosDeTabla(tabla, respuestas) {
  return tabla.criterios.reduce((suma, c) => suma + (respuestas[c.numero] ? c.si : c.no), 0);
}

// Respuestas iniciales: lo automático (PostGIS) y lo sugerido por el formulario; lo demás sin contestar
function respuestasIniciales(tablas) {
  const respuestas = {};
  for (const tabla of tablas) {
    respuestas[tabla.clave] = {};
    for (const c of tabla.criterios) {
      if (c.automatico) respuestas[tabla.clave][c.numero] = c.valor;
      else if (c.sugerido) respuestas[tabla.clave][c.numero] = true;
    }
  }
  return respuestas;
}

const hectareas = (valor) =>
  valor === null || valor === undefined ? "—" : `${Number(valor).toLocaleString("es-MX", { maximumFractionDigits: 2 })} ha`;

export default function DictamenTecnico({ solicitudes = [], emitidos = [], cargarEvaluacion, onEmitir, medirArea }) {
  const [seleccionadaId, setSeleccionadaId] = useState(null);
  const [evaluacion, setEvaluacion] = useState(null); // respuesta de /dictamenes/evaluacion-tecnica/
  const [error, setError] = useState("");
  const [respuestas, setRespuestas] = useState({}); // { ETF: { 1: true, 2: false } }
  const [arbolada, setArbolada] = useState("");
  const [observaciones, setObservaciones] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [areaTrazada, setAreaTrazada] = useState(null); // lo dibujado en el mapa; se guarda con el dictamen
  const detalleRef = useRef(null);

  const seleccionada = [...solicitudes, ...emitidos].find((s) => s.id === seleccionadaId);
  const pendiente = solicitudes.some((s) => s.id === seleccionadaId);

  const elegir = async (id) => {
    setSeleccionadaId(id);
    setEvaluacion(null);
    setError("");
    setArbolada("");
    setObservaciones("");
    setAreaTrazada(null);
    mostrarEnCelular(detalleRef);
    if (!solicitudes.some((s) => s.id === id)) return; // ya dictaminada: solo se consulta
    try {
      const datos = await cargarEvaluacion(id);
      setEvaluacion(datos);
      setRespuestas(respuestasIniciales(datos.tablas));
    } catch (e) {
      setError(e.message);
    }
  };

  const contestar = (clave, numero, valor) =>
    setRespuestas((actual) => ({ ...actual, [clave]: { ...actual[clave], [numero]: valor } }));

  // ----- Lo que falta para poder emitir -----
  const tablas = evaluacion?.tablas ?? [];
  const sinContestar = tablas.reduce(
    (total, t) => total + t.criterios.filter((c) => typeof respuestas[t.clave]?.[c.numero] !== "boolean").length,
    0
  );
  const puntosPorTabla = tablas.map((t) => puntosDeTabla(t, respuestas[t.clave] ?? {}));
  const puntaje = puntosPorTabla.length ? puntosPorTabla.reduce((a, b) => a + b, 0) / puntosPorTabla.length : null;

  const numeroArbolada = arbolada === "" ? null : Number(arbolada);
  const faltaArbolada = evaluacion?.pide_superficie_arbolada && numeroArbolada === null;
  const arboladaMayor = numeroArbolada !== null && evaluacion?.superficie_total != null && numeroArbolada > evaluacion.superficie_total;
  const debajoDelMinimo =
    numeroArbolada !== null && evaluacion?.superficie_minima != null && numeroArbolada <= Number(evaluacion.superficie_minima);

  const completo = evaluacion && sinContestar === 0 && !faltaArbolada && !arboladaMayor;
  const puedeFavorable = completo && !debajoDelMinimo;
  const puedeDesfavorable = evaluacion && observaciones.trim() && !arboladaMayor;

  const emitir = async (favorable) => {
    setEnviando(true);
    setError("");
    try {
      await onEmitir(seleccionada.id, { favorable, superficieArbolada: arbolada, evaluacion: respuestas, observaciones, areaTrazada });
      setEvaluacion(null);
    } catch (e) {
      setError(e.message);
    } finally {
      setEnviando(false);
    }
  };

  const grupo = { seleccionadaId, onElegir: elegir };

  return (
    <div className="ps-pagina">
      <header className="ps-encabezado">
        <h1 className="ps-titulo">Dictamen técnico</h1>
        <p className="ps-entrada">
          Revisa el polígono de cada solicitud de Manejo Forestal Sustentable, califícala con los criterios de las
          Reglas de Operación (num. 8.1.1.3) y emite la opinión técnica sobre su procedencia.
        </p>
      </header>

      <div className="ps-listas">
        <GrupoExpedientes
          {...grupo}
          id="dt-pendientes-titulo"
          titulo="Pendientes"
          vacio="No hay solicitudes pendientes de dictamen técnico."
          accion="Evaluar predio"
          expedientes={solicitudes}
        />
        <GrupoExpedientes
          {...grupo}
          id="dt-emitidos-titulo"
          titulo="Dictámenes técnicos emitidos"
          vacio="Aún no se ha emitido ningún dictamen técnico."
          accion="Ver resultado"
          expedientes={emitidos}
        />
      </div>

      <section className="ps-detalle" ref={detalleRef}>
        <div className="ps-detalle-cuerpo">
          {!seleccionada ? (
            <p className="ps-vacio">Elige una solicitud para evaluar su predio.</p>
          ) : (
            <>
              <header className="ps-expediente">
                <div>
                  <p className="ps-expediente-folio">Expediente {seleccionada.folio}</p>
                  <h2 className="ps-detalle-titulo">{seleccionada.nombre}</h2>
                  <p className="ps-expediente-programa">{seleccionada.programa}</p>
                </div>
                <span className={`app-etiqueta ${seleccionada.tono ?? ""}`}>{seleccionada.estadoLargo}</span>
              </header>

              {pendiente && seleccionada.plazo && <p className="ps-plazo">{seleccionada.plazo}</p>}

              <h3 className="ps-subtitulo">Lo que solicita</h3>
              <dl className="ps-datos">
                {seleccionada.pidio.map(([etiqueta, valor]) => (
                  <div key={etiqueta} className="dt-dato">
                    <dt>{etiqueta}</dt>
                    <dd>{valor}</dd>
                  </div>
                ))}
              </dl>

              <h3 className="ps-subtitulo">Polígono del predio</h3>
              {/* Mientras se dictamina, el mapa deja dibujar un área y medir sus hectáreas */}
              {pendiente && evaluacion && medirArea ? (
                <MedirArea
                  poligono={seleccionada.poligono}
                  medir={(area) => medirArea(seleccionada.id, area)}
                  onUsar={(ha) => setArbolada(String(Number(ha)))}
                  onArea={setAreaTrazada}
                />
              ) : (
                <MapaPredio
                  poligono={seleccionada.poligono}
                  alto={320}
                  areaTrazada={seleccionada.areaTrazada}
                  areaTrazadaHa={seleccionada.areaTrazadaHa}
                />
              )}
              {pendiente && evaluacion && medirArea && (
                <p className="dt-ayuda">
                  {areaTrazada
                    ? "El área dibujada se guardará con el dictamen y la persona solicitante la verá sobre su predio."
                    : "Si dibujas un área, se guardará con el dictamen y la persona solicitante la verá sobre su predio."}
                </p>
              )}

              {/* Ya dictaminada: solo el resultado */}
              {!pendiente && seleccionada.dictamenTecnico && (
                <div className="dt-resultado">
                  <p>
                    Dictamen técnico{" "}
                    <strong>{seleccionada.dictamenTecnico.resultado === "FAVORABLE" ? "favorable" : "desfavorable"}</strong>{" "}
                    emitido el {seleccionada.dictamenTecnico.fechaTexto}.
                  </p>
                  {seleccionada.dictamenTecnico.puntaje !== null && (
                    <p className="dt-puntaje-grande">
                      {seleccionada.dictamenTecnico.puntaje} <span>de 100 puntos</span>
                    </p>
                  )}
                  {seleccionada.faltaJuridico && (
                    <p className="ps-plazo">Falta el dictamen jurídico para que la solicitud sea factible.</p>
                  )}
                </div>
              )}

              {pendiente && !evaluacion && !error && <p className="ps-vacio">Calculando la superficie y las sobreposiciones…</p>}

              {pendiente && evaluacion && (
                <>
                  <h3 className="ps-subtitulo">Análisis del polígono</h3>
                  <dl className="ps-datos">
                    <div className="dt-dato">
                      <dt>Superficie del polígono (calculada)</dt>
                      <dd>{hectareas(evaluacion.superficie_total)}</dd>
                    </div>
                    <div className="dt-dato">
                      <dt>Superficie que declaró</dt>
                      <dd>{hectareas(evaluacion.superficie_declarada)}</dd>
                    </div>
                    <div className="dt-dato">
                      <dt>Sobreposición con otros predios</dt>
                      <dd className={evaluacion.sobreposiciones.length ? "dt-alerta" : ""}>
                        {evaluacion.superficie_total === null
                          ? "Sin polígono: no se puede revisar"
                          : evaluacion.sobreposiciones.length
                            ? `Se encima con ${evaluacion.sobreposiciones.join(", ")}`
                            : "Ninguna"}
                      </dd>
                    </div>
                  </dl>

                  <div className="dt-campo">
                    <label htmlFor="dt-arbolada">
                      Superficie arbolada (ha){evaluacion.pide_superficie_arbolada ? "" : " · opcional"}
                    </label>
                    <input
                      id="dt-arbolada"
                      type="number"
                      min="0"
                      step="0.01"
                      inputMode="decimal"
                      value={arbolada}
                      onChange={(e) => setArbolada(e.target.value)}
                      aria-describedby="dt-arbolada-ayuda"
                    />
                    <p id="dt-arbolada-ayuda" className="dt-ayuda">
                      Mídela en el SIG con la cobertura forestal, o dibújala en el mapa de arriba.
                      {evaluacion.superficie_minima != null &&
                        ` El Programa de Manejo Forestal pide más de ${evaluacion.superficie_minima} ha (RO 7.2).`}
                    </p>
                    {arboladaMayor && <p className="dt-error">No puede ser mayor que la superficie del polígono.</p>}
                    {debajoDelMinimo && (
                      <p className="dt-error">Por debajo del mínimo: el dictamen solo puede ser desfavorable.</p>
                    )}
                  </div>

                  {tablas.map((tabla, i) => (
                    <fieldset key={tabla.clave} className="dt-tabla">
                      <legend>
                        {tabla.titulo}
                        <span className="dt-subtotal">{puntosPorTabla[i]} / 100</span>
                      </legend>
                      <ol className="dt-criterios">
                        {tabla.criterios.map((c) => {
                          const valor = respuestas[tabla.clave]?.[c.numero];
                          const nombre = `dt-${tabla.clave}-${c.numero}`;
                          return (
                            <li key={c.numero} className={`dt-criterio ${typeof valor !== "boolean" ? "dt-criterio--pendiente" : ""}`}>
                              <span className="dt-numero">{c.numero}</span>
                              <span className="dt-texto">
                                {c.texto}
                                {c.automatico && <span className="dt-marca">Calculado con el polígono</span>}
                                {c.sugerido && !c.automatico && <span className="dt-marca">Lo marcó en el formulario</span>}
                              </span>
                              <span className="dt-opciones" role="radiogroup" aria-label={`Criterio ${c.numero}`}>
                                {[true, false].map((opcion) => (
                                  <label key={String(opcion)} className="dt-opcion">
                                    <input
                                      type="radio"
                                      name={nombre}
                                      checked={valor === opcion}
                                      disabled={c.automatico}
                                      onChange={() => contestar(tabla.clave, c.numero, opcion)}
                                    />
                                    {opcion ? "Sí" : "No"} <small>{opcion ? c.si : c.no} pts</small>
                                  </label>
                                ))}
                              </span>
                            </li>
                          );
                        })}
                      </ol>
                    </fieldset>
                  ))}

                  <p className="dt-total" aria-live="polite">
                    Puntaje: <strong>{puntaje === null ? "—" : puntaje.toFixed(2)}</strong> de 100
                    {tablas.length > 1 && " (promedio de las tablas)"}
                    {sinContestar > 0 && <span> · faltan {sinContestar} criterio(s) por contestar</span>}
                  </p>
                </>
              )}
              {error && <p className="dt-error" role="alert">{error}</p>}
            </>
          )}
        </div>

        {pendiente && evaluacion && (
          <>
            <div className="dt-observaciones">
              <label htmlFor="dt-observaciones">Opinión técnica (obligatoria si es desfavorable)</label>
              <textarea
                id="dt-observaciones"
                value={observaciones}
                onChange={(e) => setObservaciones(e.target.value)}
                placeholder="Ej. Superficie arbolada suficiente para el PMF; sin sobreposición; fuera de ANP."
              />
            </div>
            <div className="ps-acciones">
              <button
                type="button"
                className="ps-boton ps-boton--secundario"
                disabled={!puedeDesfavorable || enviando}
                onClick={() => emitir(false)}
              >
                Emitir desfavorable
              </button>
              <button
                type="button"
                className="ps-boton ps-boton--primario"
                disabled={!puedeFavorable || enviando}
                onClick={() => emitir(true)}
              >
                Emitir favorable
              </button>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
