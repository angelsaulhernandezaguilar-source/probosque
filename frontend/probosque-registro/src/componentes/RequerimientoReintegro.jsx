import { useEffect, useState } from "react";
import { useAlmacen } from "../estado/Almacen";
import { fechaLarga, pesos } from "../utilidades/reglas";
import "./ReportesCumplimiento.css"; // lista .rc-lista
import "../paginas/Finanzas.css";

// HU-4.2-02 · Consulta del requerimiento de reintegro (persona beneficiaria, en "Mis solicitudes").
// Muestra el motivo, el importe y la cuenta de PROBOSQUE donde debe devolver el apoyo.
// Si no tiene reintegros no se muestra nada.
export default function RequerimientoReintegro() {
  const { leerMisReintegros } = useAlmacen();
  const [reintegros, setReintegros] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    let vigente = true;
    leerMisReintegros()
      .then((r) => vigente && setReintegros(r))
      .catch((e) => vigente && setError(e.message));
    return () => {
      vigente = false;
    };
    // Solo al abrir la pantalla
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (error) return <p className="app-aviso app-aviso--alerta" role="alert">{error}</p>;
  if (reintegros.length === 0) return null;

  return (
    <section className="app-panel" aria-labelledby="rr-titulo">
      <h2 id="rr-titulo" className="app-subtitulo">Requerimiento de reintegro</h2>
      <p className="app-aviso app-aviso--alerta">
        PROBOSQUE te requiere devolver parte o todo el apoyo. Deposita el importe de manera inmediata en la cuenta
        indicada y usa tu folio de proyecto como referencia.
      </p>
      <ul className="rc-lista">
        {reintegros.map((r) => (
          <li key={r.id}>
            <div>
              <strong>{pesos(r.importe)} · {r.causaTexto}</strong>
              <small>Notificado el {fechaLarga(r.notificadoEl)}</small>
              <p>{r.motivo}</p>
              <dl className="app-datos">
                <dt>Banco</dt>
                <dd>{r.banco}</dd>
                <dt>CLABE</dt>
                <dd className="fi-importe">{r.clabe}</dd>
                <dt>Titular</dt>
                <dd>{r.titular}</dd>
                <dt>Referencia</dt>
                <dd>{r.folioProyecto}</dd>
              </dl>
              {r.bloqueo && (
                <p className="app-aviso app-aviso--alerta">
                  Por determinación de la instancia normativa no puedes presentar nuevas solicitudes mientras el
                  reintegro esté pendiente.
                </p>
              )}
            </div>
            {r.soportes.length > 0 && (
              <div className="rc-archivos">
                {r.soportes.map((s) => <a key={s.url} href={s.url} target="_blank" rel="noreferrer">{s.nombre}</a>)}
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
