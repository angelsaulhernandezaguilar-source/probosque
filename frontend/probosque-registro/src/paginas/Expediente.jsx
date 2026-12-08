import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ETIQUETA_ESTADO, nombreConcepto } from "../datos/catalogos";
import { useAlmacen } from "../estado/Almacen";
import { fechaHora, valePlantaDe } from "../utilidades/documentos";
import { descargarPdf } from "../utilidades/pdf";
import { fechaLarga, pesos } from "../utilidades/reglas";
import { ETIQUETA_VALE, PLAZO_RECOLECCION, conceptoDePlanta } from "../utilidades/seguimiento";
import MapaPredio from "../componentes/MapaPredio";
import { DetalleSolicitud } from "./Estatus";
import "./Listados.css";
import "./Pestanas.css";

// Expediente completo como una carpeta con pestañas. Junta en un solo lugar TODO lo que el sistema generó
// para una solicitud, para revisarlo como evidencia: documentos, dictámenes, contrato y firma, pagos con sus
// comprobantes, reportes, inspecciones, vales de planta, visitas de campo, historial. Solo lectura.
// Lo abren todos los roles que le agregan algo (ROLES_EXPEDIENTE en datos/usuarios.js). Cada vez que se abre, o con
// el botón "Actualizar", vuelve a pedir todo a Django: así muestra lo que se haya agregado en el momento del trámite.
// Analogía con Express: es una ruta GET /expediente/:folio que hace varios fetch en paralelo y los pinta.
const PESTANAS = [
  ["solicitud", "Solicitud"],
  ["dictamenes", "Dictámenes"],
  ["contrato", "Contrato"],
  ["pagos", "Pagos"],
  ["seguimiento", "Seguimiento"],
  ["historial", "Historial"],
];

const Archivo = ({ url, nombre, children }) =>
  url ? <a href={url} target="_blank" rel="noreferrer">{children ?? nombre ?? "Ver archivo"}</a> : <span>—</span>;

export default function Expediente() {
  const { folio } = useParams();
  const almacen = useAlmacen();
  const solicitud = almacen.solicitudes.find((s) => s.folio === folio);
  const [pestana, setPestana] = useState("solicitud");
  const [evidencias, setEvidencias] = useState(null);
  const [version, setVersion] = useState(0); // al cambiar, se vuelven a pedir las evidencias
  const [actualizadoEn, setActualizadoEn] = useState(null);
  const [actualizando, setActualizando] = useState(false);

  // Trae otra vez las solicitudes (estado, historial, dictámenes) y luego las evidencias
  const actualizar = async () => {
    setActualizando(true);
    try {
      await almacen.recargar();
    } finally {
      setActualizando(false);
      setVersion((v) => v + 1);
    }
  };
  // Al abrir el expediente siempre se piden los datos más recientes
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { actualizar(); }, [folio]);

  useEffect(() => {
    if (!solicitud) return undefined;
    let vigente = true;
    const id = solicitud.id;
    // allSettled: si una parte falla (por ejemplo, un programa sin diagnóstico) lo demás se muestra igual
    Promise.allSettled([
      almacen.leerFirmas(),
      almacen.leerFormalizaciones(),
      almacen.leerMinistraciones(`?solicitud=${id}`),
      almacen.bitacoraDe(id),
      almacen.leerReintegros(),
      almacen.diagnosticoDe(id),
      almacen.soportesDeFormalizacion(id), // datos bancarios (HU-2.9-01)
      almacen.leerValesPlanta(), // vales de planta (HU-3.3-01)
    ]).then((r) => {
      if (!vigente) return;
      const valor = (i, otro) => (r[i].status === "fulfilled" ? r[i].value : otro);
      setEvidencias({
        firma: valor(0, {})[id] ?? null,
        formalizacion: valor(1, {})[id] ?? null,
        ministraciones: valor(2, []),
        bitacora: valor(3, { reportes: [], inspecciones: [] }),
        reintegros: valor(4, []).filter((x) => x.solicitud === id),
        diagnostico: valor(5, {})?.diagnostico ?? null,
        cuenta: valor(6, null),
        vales: valor(7, []).filter((v) => v.solicitud === id),
      });
      setActualizadoEn(new Date());
    });
    return () => {
      vigente = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [solicitud?.id, version]);

  if (almacen.cargando) return <p className="app-aviso app-aviso--suelto" role="status">Cargando...</p>;
  if (!solicitud) return <p className="app-aviso app-aviso--alerta app-aviso--suelto">No existe la solicitud {folio}.</p>;

  const e = evidencias;
  const pagadas = e?.ministraciones.filter((m) => m.estado === "PAGADA") ?? [];
  const cuenta = {
    dictamenes: solicitud.dictamenes.length + (e?.diagnostico ? 1 : 0),
    contrato: (almacen.contratos[solicitud.id] ? 1 : 0) + (e?.cuenta ? 1 : 0) + (e?.firma ? 1 : 0) + (e?.formalizacion ? 1 : 0),
    pagos: pagadas.length,
    seguimiento: (e?.bitacora.reportes.length ?? 0) + (e?.bitacora.inspecciones.length ?? 0) + (e?.vales.length ?? 0),
  };

  const contrato = almacen.contratos[solicitud.id];
  const convocatoria = almacen.convocatorias.find((c) => c.id === solicitud.convocatoriaId);
  const envio = solicitud.historial.filter((h) => h.evento === "CONTRATO_ENVIADO").at(-1);

  return (
    <div className="app-pagina">
      <p><Link to="/expedientes">← Todos los expedientes</Link></p>
      <h1 className="app-titulo">Expediente {solicitud.folioProyecto || solicitud.folio}</h1>
      <p className="app-entrada">
        {solicitud.folio} · <strong>{ETIQUETA_ESTADO[solicitud.estado] ?? solicitud.estado}</strong>
        {solicitud.montoAprobado != null && ` · Monto aprobado ${pesos(solicitud.montoAprobado)}`}
      </p>
      <p className="fo-nota" aria-live="polite">
        {actualizando ? "Actualizando…" : actualizadoEn && `Datos al ${actualizadoEn.toLocaleString("es-MX")}. `}
        <button type="button" className="app-boton" onClick={actualizar} disabled={actualizando}>Actualizar</button>
      </p>

      <div className="pestanas" role="tablist" aria-label="Carpetas del expediente">
        {PESTANAS.map(([clave, texto]) => (
          <button key={clave} type="button" role="tab" aria-selected={pestana === clave}
            className={`pestana ${pestana === clave ? "pestana--activa" : ""}`} onClick={() => setPestana(clave)}>
            {texto}
            {cuenta[clave] > 0 && <small className="pestana-cuenta">{cuenta[clave]}</small>}
          </button>
        ))}
      </div>

      {pestana === "solicitud" && (
        <>
          <section className="app-panel">
            <h2 className="app-subtitulo">Documentos que entregó el solicitante</h2>
            {solicitud.documentos.length === 0 ? <p className="app-vacio">Sin documentos.</p> : (
              <ul className="exp-lista">
                {solicitud.documentos.map((d) => <li key={d.id}><Archivo url={d.url}>{d.nombre}</Archivo></li>)}
              </ul>
            )}
          </section>
          <DetalleSolicitud solicitud={solicitud} />
        </>
      )}

      {pestana !== "solicitud" && e === null && <p className="app-aviso" role="status">Cargando evidencias...</p>}

      {pestana === "dictamenes" && e && (
        <section className="app-panel">
          {solicitud.dictamenes.length === 0 && <p className="app-vacio">Todavía no hay dictámenes.</p>}
          {solicitud.dictamenes.map((d) => (
            <article key={d.tipo} className="exp-bloque">
              <h2 className="app-subtitulo">
                Dictamen {d.tipo === "TECNICO" ? "técnico" : "jurídico"} · {d.resultado === "FAVORABLE" ? "Favorable" : "Desfavorable"}
              </h2>
              <p>Emitido el {fechaLarga(d.fecha)}{d.puntaje != null && ` · Puntaje ${d.puntaje}`}</p>
              {d.desglose?.length > 0 && (
                <table className="li-tabla">
                  <thead><tr><th scope="col">Criterio</th><th scope="col">¿Cumple?</th><th scope="col" className="li-numero">Puntos</th></tr></thead>
                  <tbody>
                    {d.desglose.map((c) => (
                      <tr key={c.criterio}><td>{c.criterio}. {c.texto}</td><td>{c.cumple ? "Sí" : "No"}</td><td className="li-numero">{c.puntos}</td></tr>
                    ))}
                  </tbody>
                </table>
              )}
              {(d.tipo === "JURIDICO" || solicitud.programa === "restauracion") && (
                <p>
                  <Link to={d.tipo === "TECNICO" ? `/documento/dictamen-tecnico/${solicitud.folio}` : `/dictamen/${solicitud.folio}`}>
                    Ver el dictamen en PDF
                  </Link>
                </p>
              )}
            </article>
          ))}
          {e.diagnostico && (
            <article className="exp-bloque">
              <h2 className="app-subtitulo">Diagnóstico técnico de campo · {e.diagnostico.resultado}</h2>
              <p>Visita del {fechaLarga(e.diagnostico.fecha_visita)} por {e.diagnostico.tecnico}</p>
              {e.diagnostico.poligono_declarado && (
                <>
                  <MapaPredio poligono={e.diagnostico.poligono_declarado} capaCampo={e.diagnostico.poligono} alto={240} mostrarDelegaciones={false} />
                  <p>El polígono de campo cubre el {e.diagnostico.coincidencia}% de lo declarado.</p>
                </>
              )}
              {e.diagnostico.desviaciones && <p><strong>Desviaciones:</strong> {e.diagnostico.desviaciones}</p>}
              {e.diagnostico.observaciones && <p>Observaciones: {e.diagnostico.observaciones}</p>}
              <p>
                <Link to={`/documento/diagnostico/${solicitud.folio}`}>Ver el diagnóstico en PDF</Link>
                {e.diagnostico.evidencias?.length > 0 && ` · ${e.diagnostico.evidencias.length} foto(s) de evidencia`}
              </p>
            </article>
          )}
        </section>
      )}

      {pestana === "contrato" && e && (
        <section className="app-panel">
          <dl className="app-datos">
            <dt>Contrato elaborado (Unidad Jurídica)</dt>
            <dd>
              {contrato
                ? <>{contrato.superficie} ha · elaborado el {fechaLarga(contrato.generadoEl)}
                    {contrato.validadoEl ? ` · validado el ${fechaLarga(contrato.validadoEl)}` : " · sin validar"}</>
                : "Sin elaborar"}
            </dd>
            <dt>Contrato de adhesión enviado (Comité)</dt>
            <dd>{envio ? `${fechaLarga(envio.fecha)} · ${envio.nota}` : "Sin enviar"}</dd>
            <dt>Datos bancarios del beneficiario</dt>
            <dd>
              {e.cuenta
                ? <>{e.cuenta.banco} · CLABE terminación {e.cuenta.clabe.slice(-4)} · titular {e.cuenta.titular} ·{" "}
                    <Archivo url={e.cuenta.estadoCuentaUrl}>estado de cuenta</Archivo></>
                : "Sin capturar"}
            </dd>
            <dt>Firma del beneficiario</dt>
            <dd>
              {e.firma ? (
                <>Firmado el {fechaHora(e.firma.firmadoEn)} por {e.firma.firmante} ·{" "}
                  <Archivo url={e.firma.contratoUrl}>contrato firmado (PDF)</Archivo>
                  <small className="exp-huella">Huella SHA-256: {e.firma.huella}</small></>
              ) : "Sin firmar"}
            </dd>
            <dt>Formalización</dt>
            <dd>
              {e.formalizacion ? (
                <>Formalizado el {fechaLarga(e.formalizacion.firmadoEl)}; obligaciones hasta el {fechaLarga(e.formalizacion.fechaLimite)} ·{" "}
                  <Archivo url={e.formalizacion.contratoFirmadoUrl}>contrato (PDF)</Archivo></>
              ) : "Sin formalizar"}
            </dd>
          </dl>
        </section>
      )}

      {pestana === "pagos" && e && (
        <section className="app-panel">
          {e.ministraciones.length === 0 ? (
            <p className="app-vacio">Todavía no se asignan ministraciones.</p>
          ) : (
            <table className="li-tabla">
              <thead>
                <tr>
                  <th scope="col">Ministración</th><th scope="col" className="li-numero">Monto</th><th scope="col">Estado</th>
                  <th scope="col">Soportes</th><th scope="col">Comprobante</th>
                </tr>
              </thead>
              <tbody>
                {e.ministraciones.map((m) => (
                  <tr key={m.id}>
                    <td>{m.numero} de {m.deTotal}</td>
                    <td className="li-numero">{pesos(m.monto)}</td>
                    <td>{m.estado === "PAGADA" ? `Pagada el ${fechaLarga(m.pagadaEl)}` : m.estado === "EN_TRAMITE" ? "En trámite" : "Programada"}
                      {m.notificadaEl && <small>Avisada el {fechaLarga(m.notificadaEl)}</small>}</td>
                    <td>{m.soportes.map((s) => <div key={s.id}><Archivo url={s.url}>{s.tipoTexto}</Archivo></div>)}</td>
                    <td><Archivo url={m.comprobanteUrl}>{m.referencia || "Comprobante"}</Archivo></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="fo-nota">Pagado: {pesos(pagadas.reduce((t, m) => t + m.monto, 0))} de {pesos(e.ministraciones.reduce((t, m) => t + m.monto, 0))}.</p>
          {e.reintegros.map((r) => (
            <article key={r.id} className="exp-bloque">
              <h2 className="app-subtitulo">Reintegro · {pesos(r.importe)}</h2>
              <p>{r.causaTexto}: {r.motivo} · Notificado el {fechaLarga(r.notificadoEl)}{r.bloqueo && " · Con bloqueo"}</p>
              <p>{r.soportes.map((s) => <Archivo key={s.url} url={s.url} nombre={s.nombre} />)}</p>
            </article>
          ))}
        </section>
      )}

      {pestana === "seguimiento" && e && (
        <section className="app-panel">
          <h2 className="app-subtitulo">Reportes del beneficiario</h2>
          {e.bitacora.reportes.length === 0 ? <p className="app-vacio">Sin reportes.</p> : (
            <ul className="exp-lista">
              {e.bitacora.reportes.map((r) => (
                <li key={r.id}>
                  {r.tipoTexto} {r.periodo} · enviado el {fechaLarga(r.enviadoEl)} · <Archivo url={r.archivoUrl}>reporte (PDF)</Archivo>
                  {r.soportes.length > 0 && ` · ${r.soportes.length} soporte(s)`}
                </li>
              ))}
            </ul>
          )}
          {PLAZO_RECOLECCION[solicitud.programa] && (
            <>
              <h2 className="app-subtitulo">Vales de planta</h2>
              {e.vales.length === 0 ? <p className="app-vacio">Sin vales de planta.</p> : (
                <ul className="exp-lista">
                  {e.vales.map((v) => (
                    <li key={v.id}>
                      {v.numero} · {v.cantidad.toLocaleString("es-MX")} plantas · emitido el {fechaLarga(v.emitidoEl)} ·{" "}
                      {ETIQUETA_VALE[v.estado] ?? v.estado}{v.entregadoEl && ` el ${fechaLarga(v.entregadoEl)}`} ·{" "}
                      <button type="button" className="app-boton" onClick={() => descargarPdf(valePlantaDe({
                        solicitud, convocatoria, vale: v, concepto: conceptoDePlanta(solicitud, nombreConcepto),
                        plazo: PLAZO_RECOLECCION[solicitud.programa],
                      }))}>Vale (PDF)</button>
                      {v.cartaCompromisoUrl && <> · <Archivo url={v.cartaCompromisoUrl}>carta compromiso</Archivo></>}
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}
          <h2 className="app-subtitulo">Inspecciones</h2>
          {e.bitacora.inspecciones.length === 0 ? <p className="app-vacio">Sin inspecciones.</p> : (
            <ul className="exp-lista">
              {e.bitacora.inspecciones.map((i) => (
                <li key={i.id}>
                  {i.obligacionTexto} ({i.modalidadTexto}) del {fechaLarga(i.fecha)} · {i.resultado === "CUMPLE" ? "Cumple" : "No cumple"}
                  {i.observaciones && ` · ${i.observaciones}`} · <Archivo url={i.formatoUrl}>formato</Archivo>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      {pestana === "historial" && (
        <section className="app-panel">
          <ol className="app-historial">
            {solicitud.historial.map((h, i) => (
              <li key={i}>
                <time dateTime={h.fecha}>{fechaLarga(h.fecha)}</time>
                <span>{h.nota}</span>
              </li>
            ))}
          </ol>
        </section>
      )}
    </div>
  );
}
