import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAlmacen } from "../estado/Almacen";
import { useSesion } from "../estado/Sesion";
import { fechaLarga, pesos } from "../utilidades/reglas";
import "./Listados.css";
import "./Contratos.css";
import "./Formalizacion.css";

// Cola de atención del Comité de Admisión (RO 9.4.1 y 9.4.3).
// Cada expediente con dictamen jurídico favorable se asigna a UN integrante (Secretaría Técnica o Vocal),
// repartiendo parejo y en orden de llegada. Cada quien lo revisa y vota "A favor" o "En contra" con su
// comentario; el listado definitivo no se aprueba mientras falte una revisión.
//   todos = false → "Mi cola" (solo lo que me tocó) · todos = true → la Presidencia ve el avance de todos.
export default function ColaComite({ todos = false }) {
  const { leerCola, revisarExpediente, leerMiembrosComite } = useAlmacen();
  const { usuario } = useSesion();
  const [cola, setCola] = useState(null); // null = cargando
  const [miembros, setMiembros] = useState([]);
  const [abierta, setAbierta] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let vigente = true;
    Promise.all([leerCola(todos ? "" : usuario.correo), leerMiembrosComite()])
      .then(([c, m]) => vigente && (setCola(c), setMiembros(m.miembros)))
      .catch((e) => vigente && (setCola([]), setError(e.message)));
    return () => {
      vigente = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [todos, usuario.correo]);

  if (cola === null) return <p className="app-aviso app-aviso--suelto" role="status">Cargando la cola...</p>;

  const pendientes = cola.filter((r) => !r.revisadaEl);
  const reemplazar = (nueva) => setCola((antes) => antes.map((r) => (r.id === nueva.id ? nueva : r)));

  return (
    <div className="app-pagina">
      <h1 className="app-titulo">{todos ? "Cola del Comité" : "Mi cola de revisión"}</h1>
      <p className="app-entrada">
        {todos
          ? "Avance de cada integrante del Comité. Los expedientes con dictamen jurídico favorable se reparten parejo y en orden de llegada; el listado definitivo se aprueba cuando todos están revisados."
          : "Expedientes que te tocó revisar antes de que el Comité apruebe el listado definitivo. Revisa el expediente y vota."}
      </p>
      {error && <p className="app-aviso app-aviso--alerta" role="alert">{error}</p>}

      {todos && (
        <dl className="li-resumen co-resumen">
          {miembros.map((m) => {
            const suyos = cola.filter((r) => r.miembro === m.correo);
            const faltan = suyos.filter((r) => !r.revisadaEl).length;
            return (
              <div key={m.correo} className={faltan === 0 ? "li-resumen--disponible" : undefined}>
                <dt>{m.nombre}</dt>
                <dd>{suyos.length - faltan} de {suyos.length}</dd>
              </div>
            );
          })}
        </dl>
      )}

      {cola.length === 0 ? (
        <p className="app-vacio">
          No hay expedientes en la cola. Llegan cuando la Unidad Jurídica emite un dictamen favorable.
        </p>
      ) : (
        <>
          {!todos && (
            <p className={`app-aviso ${pendientes.length ? "app-aviso--alerta" : ""}`} role="status">
              {pendientes.length
                ? `Tienes ${pendientes.length} expediente(s) por revisar.`
                : "Revisaste todos tus expedientes."}
            </p>
          )}
          <div className="li-tabla-caja">
            <table className="li-tabla">
              <thead>
                <tr>
                  <th scope="col">Folio</th>
                  <th scope="col">Solicitante</th>
                  <th scope="col" className="li-numero">Puntaje</th>
                  <th scope="col" className="li-numero">Monto</th>
                  {todos && <th scope="col">Integrante</th>}
                  <th scope="col">Revisión</th>
                  <th scope="col"><span className="co-oculto">Acciones</span></th>
                </tr>
              </thead>
              <tbody>
                {cola.map((r) => (
                  <tr key={r.id} className={r.id === abierta ? "fo-fila--abierta" : undefined}>
                    <td className="li-folio">
                      <Link to={`/expediente/${r.folio}`}>{r.folio}</Link>
                      <small>Asignado el {fechaLarga(r.asignadaEl)}</small>
                    </td>
                    <td>{r.nombre}<small>{r.programa}{r.municipio ? ` · ${r.municipio}` : ""}</small></td>
                    <td className="li-numero">{r.puntaje ?? "—"}</td>
                    <td className="li-numero">{r.monto ? pesos(Number(r.monto)) : "Lo captura el Comité"}</td>
                    {todos && <td>{r.miembroNombre}</td>}
                    <td>
                      {r.revisadaEl ? (
                        <>
                          <span className={`app-etiqueta ${r.voto === "EN_CONTRA" ? "app-etiqueta--negativa" : ""}`}>
                            {r.voto === "EN_CONTRA" ? "En contra" : "A favor"}
                          </span>
                          {r.comentario && <small>{r.comentario}</small>}
                        </>
                      ) : (
                        <span className="app-etiqueta app-etiqueta--alerta">Por revisar</span>
                      )}
                    </td>
                    <td className="li-numero">
                      {!todos && !r.revisadaEl && (
                        <button type="button" className="app-boton app-boton--primario" onClick={() => setAbierta(r.id)}>
                          Revisar
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {abierta && (
        <Voto
          revision={cola.find((r) => r.id === abierta)}
          onCancelar={() => setAbierta(null)}
          onVotar={async (voto, comentario) => {
            reemplazar(await revisarExpediente(abierta, voto, comentario));
            setAbierta(null);
          }}
        />
      )}
    </div>
  );
}

// Formulario del voto: "En contra" pide el motivo (queda en el acta y en el historial del expediente)
function Voto({ revision, onCancelar, onVotar }) {
  const [comentario, setComentario] = useState("");
  const [error, setError] = useState("");
  const [guardando, setGuardando] = useState(false);

  const votar = async (voto) => {
    if (voto === "EN_CONTRA" && !comentario.trim()) {
      setError("Explica por qué votas en contra: queda en el acta del Comité.");
      return;
    }
    setGuardando(true);
    setError("");
    try {
      await onVotar(voto, comentario);
    } catch (e) {
      setError(e.message);
      setGuardando(false);
    }
  };

  return (
    <section className="app-panel co-editor" aria-labelledby="voto-titulo">
      <header className="co-encabezado">
        <div>
          <h2 id="voto-titulo">Revisión · {revision.folio}</h2>
          <p className="co-folio">{revision.nombre} · {revision.programa}</p>
        </div>
        <button type="button" className="app-boton" onClick={onCancelar}>Cerrar</button>
      </header>
      <p className="fo-nota">
        Consulta el expediente completo (documentos, dictámenes y mapa) en{" "}
        <Link to={`/expediente/${revision.folio}`}>su carpeta</Link> antes de votar.
      </p>
      <div className="app-campo">
        <label htmlFor="voto-comentario">Comentario (obligatorio si votas en contra)</label>
        <textarea id="voto-comentario" rows={3} value={comentario} onChange={(e) => setComentario(e.target.value)} />
      </div>
      {error && <p className="app-aviso app-aviso--alerta" role="alert">{error}</p>}
      <div className="fo-acciones">
        <button type="button" className="app-boton" disabled={guardando} onClick={() => votar("EN_CONTRA")}>En contra</button>
        <button type="button" className="app-boton app-boton--primario" disabled={guardando} onClick={() => votar("A_FAVOR")}>
          A favor
        </button>
      </div>
    </section>
  );
}
