import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAlmacen } from "../estado/Almacen";
import { certificadoGraduacionDe, informeFinalDe } from "../utilidades/documentos";
import { descargarPdf } from "../utilidades/pdf";
import { fechaLarga, pesos } from "../utilidades/reglas";
import "./Listados.css";
import "./Contratos.css";
import "./Formalizacion.css";
import "./Pestanas.css";

// Presidencia del Comité · cierre de acciones del Comité:
//   HU-5.1-01 Cierre del expediente e informe final (y el informe estadístico por programa)
//   HU-5.3-01 Envío de datos finales al Padrón Único (CSV de los expedientes concluidos)
// Un expediente se cierra cuando la persona cumplió y se le pagó todo; si falta algo, se dice qué y quién sigue.
const PESTANAS = [
  ["cerrar", "Por cerrar"],
  ["cerrados", "Cerrados"],
  ["estadisticas", "Informe estadístico"],
];

export default function CierreExpedientes() {
  const { leerPendientesDeCierre, leerCierres, leerEstadisticas, cerrarExpediente, urlPadron } = useAlmacen();
  const [pestana, setPestana] = useState("cerrar");
  const [datos, setDatos] = useState(null); // { pendientes, cierres, estadisticas }
  const [abierta, setAbierta] = useState(null);
  const [acuerdo, setAcuerdo] = useState("");
  const [aviso, setAviso] = useState(null);
  const [guardando, setGuardando] = useState(false);

  const cargar = () =>
    Promise.all([leerPendientesDeCierre(), leerCierres(), leerEstadisticas()])
      .then(([pendientes, cierres, estadisticas]) => setDatos({ pendientes, cierres, estadisticas }))
      .catch((e) => (setDatos({ pendientes: [], cierres: [], estadisticas: [] }), setAviso({ texto: e.message, error: true })));

  useEffect(() => {
    cargar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (datos === null) return <p className="app-aviso app-aviso--suelto" role="status">Cargando expedientes...</p>;

  const listos = datos.pendientes.filter((p) => !p.bloqueo);

  const cerrar = async (p) => {
    setGuardando(true);
    setAviso(null);
    try {
      await cerrarExpediente(p.solicitud, acuerdo);
      setAviso({ texto: `${p.folioProyecto}: expediente cerrado. Ya puedes descargar su informe final.` });
      setAbierta(null);
      setAcuerdo("");
      await cargar();
    } catch (e) {
      setAviso({ texto: e.message, error: true });
    } finally {
      setGuardando(false);
    }
  };

  const total = (campo) => datos.estadisticas.reduce((t, e) => t + Number(e[campo] ?? 0), 0);

  return (
    <div className="app-pagina">
      <h1 className="app-titulo">Cierre de expedientes</h1>
      <p className="app-entrada">
        Registra el acuerdo de cierre del Comité, descarga el informe final de cada persona beneficiaria, consulta el
        informe estadístico por programa y exporta el padrón de quienes concluyeron.
      </p>
      {aviso && <p className={`app-aviso ${aviso.error ? "app-aviso--alerta" : ""}`} role="status">{aviso.texto}</p>}

      <dl className="li-resumen co-resumen">
        <div><dt>Listos para cerrar</dt><dd>{listos.length}</dd></div>
        <div><dt>Todavía en seguimiento</dt><dd>{datos.pendientes.length - listos.length}</dd></div>
        <div className="li-resumen--disponible"><dt>Cerrados</dt><dd>{datos.cierres.length}</dd></div>
      </dl>

      <div className="pestanas" role="tablist" aria-label="Secciones del cierre">
        {PESTANAS.map(([clave, texto]) => (
          <button key={clave} type="button" role="tab" aria-selected={pestana === clave}
            className={`pestana ${pestana === clave ? "pestana--activa" : ""}`} onClick={() => setPestana(clave)}>
            {texto}
            {clave === "cerrar" && listos.length > 0 && <b className="app-contador">{listos.length}</b>}
          </button>
        ))}
      </div>

      {pestana === "cerrar" && (
        datos.pendientes.length === 0 ? (
          <p className="app-vacio">No hay personas beneficiarias con el expediente abierto.</p>
        ) : (
          <div className="li-tabla-caja">
            <table className="li-tabla">
              <thead>
                <tr>
                  <th scope="col">Folio de proyecto</th>
                  <th scope="col">Beneficiario</th>
                  <th scope="col">¿Se puede cerrar?</th>
                  <th scope="col"><span className="co-oculto">Acciones</span></th>
                </tr>
              </thead>
              <tbody>
                {datos.pendientes.map((p) => (
                  <tr key={p.solicitud} className={abierta === p.solicitud ? "fo-fila--abierta" : undefined}>
                    <td className="li-folio"><Link to={`/expediente/${p.folio}`}>{p.folioProyecto}</Link><small>{p.folio}</small></td>
                    <td>{p.nombre}<small>{p.programa}</small></td>
                    <td>
                      {p.bloqueo ? (
                        <><span className="app-etiqueta app-etiqueta--cerrada">En seguimiento</span><small>{p.bloqueo}</small></>
                      ) : (
                        <span className="app-etiqueta">Cumplió: listo para cerrar</span>
                      )}
                    </td>
                    <td className="li-numero">
                      {!p.bloqueo && abierta !== p.solicitud && (
                        <button type="button" className="app-boton app-boton--primario" onClick={() => setAbierta(p.solicitud)}>
                          Cerrar expediente
                        </button>
                      )}
                      {abierta === p.solicitud && (
                        <div className="app-campo cierre-acuerdo">
                          <label htmlFor="cierre-acuerdo">Acuerdo del Comité</label>
                          <input id="cierre-acuerdo" value={acuerdo} placeholder="Ej. CAS/RHF/05/2026"
                            onChange={(e) => setAcuerdo(e.target.value)} />
                          <div className="fo-acciones">
                            <button type="button" className="app-boton" onClick={() => setAbierta(null)}>Cancelar</button>
                            <button type="button" className="app-boton app-boton--primario" disabled={!acuerdo.trim() || guardando}
                              onClick={() => cerrar(p)}>
                              {guardando ? "Cerrando..." : "Confirmar cierre"}
                            </button>
                          </div>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      )}

      {pestana === "cerrados" && (
        <>
          <div className="fo-acciones">
            {/* HU-5.3-01: el CSV abre en Excel y es lo que se envía al Padrón Único */}
            <a className="app-boton app-boton--primario" href={urlPadron}>Exportar padrón (CSV)</a>
          </div>
          {datos.cierres.length === 0 ? (
            <p className="app-vacio">Todavía no hay expedientes cerrados.</p>
          ) : (
            <div className="li-tabla-caja">
              <table className="li-tabla">
                <thead>
                  <tr>
                    <th scope="col">Folio de proyecto</th>
                    <th scope="col">Beneficiario</th>
                    <th scope="col" className="li-numero">Pagado</th>
                    <th scope="col">Cierre</th>
                    <th scope="col"><span className="co-oculto">Informe</span></th>
                  </tr>
                </thead>
                <tbody>
                  {datos.cierres.map((c) => (
                    <tr key={c.solicitud}>
                      <td className="li-folio"><Link to={`/expediente/${c.folio}`}>{c.folioProyecto}</Link><small>{c.folio}</small></td>
                      <td>{c.nombre}<small>{c.programa}</small></td>
                      <td className="li-numero">{pesos(Number(c.informe?.totalPagado ?? 0))}</td>
                      <td>{fechaLarga(c.cerradoEl)}<small>Acuerdo {c.acuerdo}</small></td>
                      <td className="li-numero">
                        <button type="button" className="app-boton" onClick={() => descargarPdf(informeFinalDe(c))}>
                          Informe final (PDF)
                        </button>{" "}
                        <button type="button" className="app-boton" onClick={() => descargarPdf(certificadoGraduacionDe(c))}>
                          Certificado (PDF)
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {pestana === "estadisticas" && (
        <div className="li-tabla-caja">
          <table className="li-tabla">
            <thead>
              <tr>
                <th scope="col">Programa</th>
                <th scope="col" className="li-numero">Solicitudes</th>
                <th scope="col" className="li-numero">No factibles</th>
                <th scope="col" className="li-numero">Beneficiarias</th>
                <th scope="col" className="li-numero">Monto aprobado</th>
                <th scope="col" className="li-numero">Monto pagado</th>
                <th scope="col" className="li-numero">Cerrados</th>
              </tr>
            </thead>
            <tbody>
              {datos.estadisticas.map((e) => (
                <tr key={e.clave}>
                  <td>{e.programa}</td>
                  <td className="li-numero">{e.solicitudes}</td>
                  <td className="li-numero">{e.porEstado.NO_FACTIBLE ?? 0}</td>
                  <td className="li-numero">{e.beneficiarias}</td>
                  <td className="li-numero">{pesos(e.montoAprobado)}</td>
                  <td className="li-numero">{pesos(e.montoPagado)}</td>
                  <td className="li-numero">{e.cerrados}</td>
                </tr>
              ))}
              <tr className="li-total">
                <th scope="row">Total</th>
                <td className="li-numero">{total("solicitudes")}</td>
                <td className="li-numero">{datos.estadisticas.reduce((t, e) => t + (e.porEstado.NO_FACTIBLE ?? 0), 0)}</td>
                <td className="li-numero">{total("beneficiarias")}</td>
                <td className="li-numero">{pesos(total("montoAprobado"))}</td>
                <td className="li-numero">{pesos(total("montoPagado"))}</td>
                <td className="li-numero">{total("cerrados")}</td>
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
