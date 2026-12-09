import { useEffect, useState } from "react";
import { ESTADOS, ESTADO_CORTO, TONO_ESTADO, nombrePrograma } from "../datos/catalogos";
import ZonaArchivo from "../componentes/ZonaArchivo";
import { useAlmacen } from "../estado/Almacen";
import { nombreSolicitante } from "../utilidades/resultados";
import { fechaLarga, hoyISO, pesos } from "../utilidades/reglas";
import "./Listados.css";
import "./Contratos.css";
import "./Formalizacion.css";

// N9 y N21 · Suspensiones, bajas y sustituciones (Comité). Reglas de Operación de MFS:
//   8.1.9.1 suspensión temporal: se detienen los pagos hasta que la persona subsane (plazo que fija el Comité).
//   8.1.9.2 baja: la solicitud pasa a BAJA; si fue por incumplimiento, la persona entra al Listado de Personas
//           Beneficiarias Incumplidas y no puede volver a solicitar hasta comprobar que cumplió.
//   10.2    sustitución: a) asume la segunda persona beneficiaria (carta poder notariada); b) el lugar de una baja
//           pasa a una solicitud factible de la lista de espera de la misma convocatoria.
// Django revisa todas las reglas; aquí solo se arma el formulario.
const CAUSAS = [
  ["INCUMPLIMIENTO", "Incumplimiento de obligaciones o de las condiciones de elegibilidad (8.1.8; 8.1.9.2 a y g)"],
  ["INFORMACION_FALSA", "Información falsa o no veraz (8.1.9.1; 8.1.9.2 b y f)"],
  ["CONFLICTO", "Conflicto o litigio de propiedad, posesión o representación (8.1.9.2 c)"],
  ["DESVIO", "Uso de los recursos para fines distintos (8.1.9.2 d)"],
  ["SIN_FIRMA", "No firmó el contrato en 10 días hábiles o no entregó la documentación (8.1.9.2 e)"],
  ["DESISTIMIENTO", "Desistimiento por escrito (8.1.9.2 h)"],
  ["FALLECIMIENTO", "Fallecimiento sin aviso de la segunda persona beneficiaria en 30 días hábiles (8.1.9.2 i)"],
  ["VENTA_ILEGAL", "Venta ilegal de producto forestal maderable (8.1.9.2 j)"],
  ["DOBLE_APOYO", "Otro programa con el mismo propósito en la misma área (8.1.9.2 k)"],
  ["SIN_ACTA", "Sin acta de elección de órganos de representación (8.1.9.2 l)"],
];
const textoCausa = (clave) => CAUSAS.find(([c]) => c === clave)?.[1] ?? clave;

export default function Sanciones() {
  const { solicitudes, convocatorias, cargando, leerSanciones, leerSustituciones, levantarSancion } = useAlmacen();
  const [sanciones, setSanciones] = useState(null); // null = cargando
  const [sustituciones, setSustituciones] = useState([]);
  const [editor, setEditor] = useState(null); // { modo: "sancion" | "sustitucion", fila }
  const [aviso, setAviso] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let vigente = true;
    Promise.all([leerSanciones(), leerSustituciones()])
      .then(([s, x]) => vigente && (setSanciones(s), setSustituciones(x)))
      .catch((e) => vigente && (setSanciones([]), setError(e.message)));
    return () => {
      vigente = false;
    };
    // Solo al abrir la pantalla
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if ((cargando && convocatorias.length === 0) || sanciones === null) {
    return <p className="app-aviso app-aviso--suelto" role="status">Cargando personas beneficiarias...</p>;
  }

  const filas = solicitudes
    .filter((s) => s.estado === ESTADOS.BENEFICIARIO || s.estado === ESTADOS.BAJA)
    .map((s) => ({
      solicitud: s,
      programa: convocatorias.find((c) => c.id === s.convocatoriaId)?.programa ?? "",
      sanciones: sanciones.filter((x) => x.solicitud === s.id),
      sustituida: sustituciones.some((x) => x.sale === s.id && x.tipo === "LISTA_ESPERA"),
    }))
    .sort((a, b) => String(a.solicitud.folioProyecto).localeCompare(String(b.solicitud.folioProyecto)));

  const levantar = async (sancion) => {
    const nota = window.prompt?.("¿Cómo subsanó o comprobó que cumplió?") ?? null;
    if (!nota) {
      setError("Para levantar la sanción escribe cómo subsanó la persona (usa el botón otra vez).");
      return;
    }
    try {
      const nueva = await levantarSancion(sancion.id, nota);
      setSanciones(sanciones.map((x) => (x.id === nueva.id ? nueva : x)));
      setAviso(`${sancion.folio}: se levantó la ${sancion.tipo === "BAJA" ? "inclusión en el Listado de Incumplidas" : "suspensión"}.`);
      setError("");
    } catch (e) {
      setError(e.message);
    }
  };

  const listo = (texto, cambios) => {
    if (cambios.sancion) setSanciones([cambios.sancion, ...sanciones]);
    if (cambios.sustitucion) setSustituciones([cambios.sustitucion, ...sustituciones]);
    setEditor(null);
    setAviso(texto);
  };

  return (
    <div className="app-pagina">
      <h1 className="app-titulo">Sanciones y sustituciones</h1>
      <p className="app-entrada">
        Registra los acuerdos del Comité: suspensión temporal del apoyo, baja del programa y sustitución de personas
        beneficiarias (Reglas de Operación 8.1.9 y 10.2).
      </p>

      {error && <p className="app-aviso app-aviso--alerta" role="alert">{error}</p>}
      {aviso && <p className="app-aviso" role="status">{aviso}</p>}

      {editor?.modo === "sancion" && (
        <EditorSancion fila={editor.fila} onCancelar={() => setEditor(null)} onListo={listo} />
      )}
      {editor?.modo === "sustitucion" && (
        <EditorSustitucion fila={editor.fila} solicitudes={solicitudes} onCancelar={() => setEditor(null)} onListo={listo} />
      )}

      <section className="app-panel">
        {filas.length === 0 ? (
          <p>Todavía no hay personas beneficiarias.</p>
        ) : (
          <div className="li-tabla-caja">
            <table className="li-tabla">
              <thead>
                <tr>
                  <th scope="col">Folio de proyecto</th>
                  <th scope="col">Persona beneficiaria</th>
                  <th scope="col">Estado</th>
                  <th scope="col">Sanciones</th>
                  <th scope="col">Acciones</th>
                </tr>
              </thead>
              <tbody>
                {filas.map((f) => {
                  const s = f.solicitud;
                  const enBaja = s.estado === ESTADOS.BAJA;
                  return (
                    <tr key={s.id}>
                      <td>{s.folioProyecto}<br /><small>{nombrePrograma(f.programa)}</small></td>
                      <td>{nombreSolicitante(s)}</td>
                      <td><span className={`app-etiqueta ${TONO_ESTADO[s.estado] ?? ""}`}>{ESTADO_CORTO[s.estado]}</span></td>
                      <td>
                        {f.sanciones.length === 0 && <small>Ninguna</small>}
                        {f.sanciones.map((x) => (
                          <div key={x.id}>
                            <strong>{x.tipo === "BAJA" ? "Baja" : "Suspensión"}</strong> · {fechaLarga(x.fecha)}
                            {x.hasta && <> · subsana hasta {fechaLarga(x.hasta)}</>}
                            <br />
                            <small>{textoCausa(x.causa)}</small>
                            {x.bloquea && <><br /><small>En el Listado de Personas Beneficiarias Incumplidas</small></>}
                            {x.levantadaEl && <><br /><small>Levantada el {fechaLarga(x.levantadaEl)}</small></>}
                            {(x.tipo === "SUSPENSION" ? x.vigente : x.bloquea) && (
                              <button type="button" className="app-boton" onClick={() => levantar(x)}>Levantar</button>
                            )}
                          </div>
                        ))}
                      </td>
                      <td>
                        {!enBaja && (
                          <button type="button" className="app-boton" onClick={() => setEditor({ modo: "sancion", fila: f })}>
                            Suspender o dar de baja
                          </button>
                        )}
                        {(!enBaja || !f.sustituida) && (
                          <button type="button" className="app-boton" onClick={() => setEditor({ modo: "sustitucion", fila: f })}>
                            Sustituir
                          </button>
                        )}
                        {enBaja && f.sustituida && <small>Lugar asignado a otra solicitud</small>}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

function EditorSancion({ fila, onCancelar, onListo }) {
  const { registrarSancion } = useAlmacen();
  const [datos, setDatos] = useState({ tipo: "SUSPENSION", causa: "INCUMPLIMIENTO", motivo: "", hasta: "" });
  const [archivo, setArchivo] = useState([]);
  const [error, setError] = useState("");
  const [guardando, setGuardando] = useState(false);
  const s = fila.solicitud;

  const guardar = async (e) => {
    e.preventDefault();
    setGuardando(true);
    setError("");
    try {
      const sancion = await registrarSancion(s.id, { ...datos, determinacion: archivo[0] ?? null });
      onListo(`${s.folioProyecto}: se registró la ${sancion.tipo === "BAJA" ? "baja" : "suspensión"}.`, { sancion });
    } catch (e) {
      setError(e.message);
      setGuardando(false);
    }
  };

  return (
    <section className="app-panel co-editor" aria-labelledby="sa-titulo">
      <h2 id="sa-titulo">Suspender o dar de baja</h2>
      <p className="co-folio">{s.folioProyecto} · {nombreSolicitante(s)}</p>
      <form onSubmit={guardar} noValidate>
        <div className="fo-campos">
          <div className="app-campo">
            <label htmlFor="sa-tipo">Acuerdo del Comité</label>
            <select id="sa-tipo" value={datos.tipo} onChange={(e) => setDatos({ ...datos, tipo: e.target.value })}>
              <option value="SUSPENSION">Suspensión temporal (8.1.9.1): se detienen los pagos</option>
              <option value="BAJA">Baja del programa (8.1.9.2)</option>
            </select>
          </div>
          {datos.tipo === "SUSPENSION" && (
            <div className="app-campo">
              <label htmlFor="sa-hasta">Plazo para subsanar</label>
              <input id="sa-hasta" type="date" min={hoyISO()} value={datos.hasta} onChange={(e) => setDatos({ ...datos, hasta: e.target.value })} />
            </div>
          )}
          <div className="app-campo fo-ancho">
            <label htmlFor="sa-causa">Causa</label>
            <select id="sa-causa" value={datos.causa} onChange={(e) => setDatos({ ...datos, causa: e.target.value })}>
              {CAUSAS.map(([clave, texto]) => <option key={clave} value={clave}>{texto}</option>)}
            </select>
          </div>
          <div className="app-campo fo-ancho">
            <label htmlFor="sa-motivo">Motivo (se informa a la persona)</label>
            <textarea id="sa-motivo" rows={3} value={datos.motivo} onChange={(e) => setDatos({ ...datos, motivo: e.target.value })} />
          </div>
          <div className="app-campo fo-ancho">
            <label htmlFor="sa-acuerdo">Acuerdo del Comité (PDF)</label>
            <ZonaArchivo id="sa-acuerdo" archivos={archivo} accept=".pdf" onCambiar={setArchivo} />
          </div>
        </div>
        {datos.tipo === "BAJA" && (
          <p className="fo-nota">
            La baja es definitiva: ya no se le paga ni se reciben sus reportes. Si la causa es un incumplimiento, la
            persona no podrá volver a solicitar mientras no compruebe que cumplió.
          </p>
        )}
        {error && <p className="app-aviso app-aviso--alerta" role="alert">{error}</p>}
        <div className="fo-acciones">
          <button type="button" className="app-boton" onClick={onCancelar} disabled={guardando}>Cancelar</button>
          <button type="submit" className="app-boton app-boton--primario" disabled={guardando}>
            {guardando ? "Guardando..." : "Registrar acuerdo"}
          </button>
        </div>
      </form>
    </section>
  );
}

function EditorSustitucion({ fila, solicitudes, onCancelar, onListo }) {
  const { registrarSustitucion } = useAlmacen();
  const s = fila.solicitud;
  const enBaja = s.estado === ESTADOS.BAJA;
  const tipo = enBaja ? "LISTA_ESPERA" : "SEGUNDA";
  // Lista de espera: factibles de la misma convocatoria que no alcanzaron presupuesto
  const espera = solicitudes.filter((x) => x.convocatoriaId === s.convocatoriaId && x.estado === ESTADOS.JURIDICO_FAVORABLE);
  const [datos, setDatos] = useState({ nuevaTitular: "", entra: "", monto: "" });
  const [archivo, setArchivo] = useState([]);
  const [error, setError] = useState("");
  const [guardando, setGuardando] = useState(false);

  const guardar = async (e) => {
    e.preventDefault();
    setGuardando(true);
    setError("");
    try {
      const sustitucion = await registrarSustitucion({ tipo, sale: s.id, ...datos, acuerdo: archivo[0] ?? null });
      onListo(
        tipo === "SEGUNDA"
          ? `${s.folioProyecto}: ${sustitucion.nuevaTitular} asume el programa.`
          : `${sustitucion.folioEntra} entra en lugar de ${sustitucion.folioSale} con ${pesos(sustitucion.monto)}.`,
        { sustitucion }
      );
    } catch (e) {
      setError(e.message);
      setGuardando(false);
    }
  };

  return (
    <section className="app-panel co-editor" aria-labelledby="su-titulo">
      <h2 id="su-titulo">Sustitución (RO 10.2 {enBaja ? "b" : "a"})</h2>
      <p className="co-folio">{s.folioProyecto} · {nombreSolicitante(s)}</p>
      <form onSubmit={guardar} noValidate>
        <div className="fo-campos">
          {enBaja ? (
            <>
              <div className="app-campo fo-ancho">
                <label htmlFor="su-entra">Solicitud de la lista de espera que entra</label>
                <select id="su-entra" value={datos.entra} onChange={(e) => setDatos({ ...datos, entra: e.target.value })}>
                  <option value="">Elige una solicitud factible</option>
                  {espera.map((x) => <option key={x.id} value={x.id}>{x.folio} · {nombreSolicitante(x)}</option>)}
                </select>
                {espera.length === 0 && <small className="fo-nota">No hay solicitudes en lista de espera en esta convocatoria.</small>}
              </div>
              <div className="app-campo">
                <label htmlFor="su-monto">Monto del apoyo</label>
                <input id="su-monto" type="number" min="0" step="0.01" value={datos.monto} onChange={(e) => setDatos({ ...datos, monto: e.target.value })} />
                <small className="fo-nota">No puede pasar de lo que la baja dejó sin cobrar.</small>
              </div>
            </>
          ) : (
            <div className="app-campo fo-ancho">
              <label htmlFor="su-titular">Segunda persona beneficiaria que asume el programa</label>
              <input id="su-titular" value={datos.nuevaTitular} onChange={(e) => setDatos({ ...datos, nuevaTitular: e.target.value })} />
            </div>
          )}
          <div className="app-campo fo-ancho">
            <label htmlFor="su-acuerdo">{enBaja ? "Acuerdo del Comité (PDF)" : "Carta poder notariada (PDF)"}</label>
            <ZonaArchivo id="su-acuerdo" archivos={archivo} accept=".pdf" onCambiar={setArchivo} />
          </div>
        </div>
        {error && <p className="app-aviso app-aviso--alerta" role="alert">{error}</p>}
        <div className="fo-acciones">
          <button type="button" className="app-boton" onClick={onCancelar} disabled={guardando}>Cancelar</button>
          <button type="submit" className="app-boton app-boton--primario" disabled={guardando}>
            {guardando ? "Guardando..." : "Registrar sustitución"}
          </button>
        </div>
      </form>
    </section>
  );
}
