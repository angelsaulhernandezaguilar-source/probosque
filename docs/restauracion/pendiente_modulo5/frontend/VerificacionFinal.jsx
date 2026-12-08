import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import ZonaArchivo from "../componentes/ZonaArchivo";
import { fechaHora } from "../utilidades/documentos";
import { useAlmacen } from "../estado/Almacen";
import { useSesion } from "../estado/Sesion";
import { beneficiariosDe } from "../utilidades/contratos";
import { fechaLarga, hoyISO, pesos } from "../utilidades/reglas";
import { resultadoVerificacion, validarVerificacion } from "../utilidades/restauracion";
import "./Listados.css";
import "./Contratos.css";
import "./Formalizacion.css";
import "../vistas/DictamenTecnico.css";

// HU-5.2-01 · Verificación técnica final (Técnico de campo de la Delegación Regional).
// Restauración Hidrológico-Forestal, RO 10.1 t) y u), 8.1.9 c) num. 4:
//   - la persona beneficiaria avisa el término de sus actividades con su informe final (HU-3.1-01);
//   - la Delegación verifica en campo dentro de los 10 días hábiles siguientes;
//   - si trabajó menos superficie que la contratada se hace un "ajuste de superficie" y el apoyo se paga por lo
//     trabajado (la diferencia se descuenta de la segunda ministración);
//   - no se aceptan ajustes menores al 70%: abajo de eso, o con un "No" en la lista, es incumplimiento y la
//     segunda ministración no se paga.
// En el sistema la visita es: hectáreas trabajadas + lista Sí/No con su fundamento + fotografías.
const RESULTADO = {
  CONCLUIDO: ["Concluido", ""],
  AJUSTE: ["Ajuste de superficie", "app-etiqueta--alerta"],
  INCUMPLIMIENTO: ["Incumplimiento", "app-etiqueta--negativa"],
};

export default function VerificacionFinal() {
  const { solicitudes, convocatorias, cargando, leerVerificaciones } = useAlmacen();
  const { usuario } = useSesion();
  const [verificaciones, setVerificaciones] = useState(null);
  const [abiertaId, setAbiertaId] = useState(null);
  const [aviso, setAviso] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let vigente = true;
    leerVerificaciones()
      .then((v) => vigente && setVerificaciones(v))
      .catch((e) => vigente && (setVerificaciones([]), setError(e.message)));
    return () => {
      vigente = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if ((cargando && convocatorias.length === 0) || verificaciones === null) {
    return <p className="app-aviso app-aviso--suelto" role="status">Cargando verificaciones...</p>;
  }

  const filas = beneficiariosDe(convocatorias, solicitudes)
    .filter((f) => f.programa === "restauracion" && f.delegacion === usuario.delegacion)
    .map((f) => ({ ...f, verificacion: verificaciones.find((v) => v.solicitud === f.id) }));
  const abierta = filas.find((f) => f.id === abiertaId);
  const informeFinal = (f) => (f.solicitud.historial ?? []).some((h) => h.evento === "REPORTE_ENVIADO" && /final/i.test(h.nota ?? ""));

  const guardada = (v) => {
    setVerificaciones((antes) => [v, ...antes.filter((x) => x.solicitud !== v.solicitud)]);
    setAviso(
      `${v.folio}: verificación final guardada (${v.porcentaje}% de la superficie). ${RESULTADO[v.resultado][0]}. ` +
        (v.resultado === "INCUMPLIMIENTO"
          ? "La segunda ministración no se paga."
          : `Segunda ministración: ${pesos(v.segunda_ministracion)}.`)
    );
  };

  return (
    <div className="app-pagina">
      <h1 className="app-titulo">Verificación final</h1>
      <p className="app-entrada">
        Cuando la persona beneficiaria de Restauración avisa que terminó sus actividades (informe final), verifica en
        campo la superficie trabajada dentro de los 10 días hábiles siguientes. Con el resultado se ajusta el apoyo y se
        libera o no la segunda ministración (RO 10.1 t y u).
      </p>

      {error && <p className="app-aviso app-aviso--alerta" role="alert">{error}</p>}
      {aviso && <p className="app-aviso" role="status">{aviso}</p>}

      {abierta && (
        <FormularioVerificacion key={abierta.id} fila={abierta} onCerrar={() => setAbiertaId(null)} onGuardada={guardada} />
      )}

      {filas.length === 0 ? (
        <p className="app-vacio">
          No hay personas beneficiarias de Restauración en tu delegación. Aparecen aquí cuando el Comité aprueba el
          listado definitivo.
        </p>
      ) : (
        <div className="li-tabla-caja">
          <table className="li-tabla">
            <thead>
              <tr>
                <th scope="col">Folio de proyecto</th>
                <th scope="col">Beneficiario</th>
                <th scope="col">Informe final</th>
                <th scope="col">Verificación</th>
                <th scope="col"><span className="co-oculto">Acciones</span></th>
              </tr>
            </thead>
            <tbody>
              {filas.map((f) => (
                <tr key={f.id} className={f.id === abiertaId ? "fo-fila--abierta" : undefined}>
                  <td className="li-folio">{f.folioProyecto}<small>{f.folio}</small></td>
                  <td>{f.nombre}<small>{f.municipio}</small></td>
                  <td>{informeFinal(f) ? "Recibido" : <span className="app-etiqueta app-etiqueta--cerrada">Pendiente</span>}</td>
                  <td>
                    {f.verificacion ? (
                      <>
                        <span className={`app-etiqueta ${RESULTADO[f.verificacion.resultado][1]}`}>{RESULTADO[f.verificacion.resultado][0]}</span>
                        <small>{f.verificacion.porcentaje}% · {fechaLarga(f.verificacion.fecha_visita)}</small>
                      </>
                    ) : (
                      <span className="app-etiqueta">Sin verificar</span>
                    )}
                  </td>
                  <td className="li-numero">
                    <div className="fo-acciones fo-acciones--junto">
                      {f.verificacion && <Link className="app-boton" to={`/documento/verificacion/${f.folio}`}>Acta PDF</Link>}
                      <button
                        type="button"
                        className={`app-boton ${f.verificacion ? "" : "app-boton--primario"}`}
                        onClick={() => {
                          setAviso("");
                          setAbiertaId(f.id);
                          window.scrollTo({ top: 0, behavior: "smooth" });
                        }}
                      >
                        {f.verificacion ? "Consultar o corregir" : "Verificar"}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

const VACIO = { fechaVisita: "", tecnico: "", superficieTrabajada: "", plantasEstablecidas: "", sobrevivencia: "", observaciones: "", firmo: false };

function FormularioVerificacion({ fila, onCerrar, onGuardada }) {
  const { verificacionDe, registrarVerificacion } = useAlmacen();
  const [guia, setGuia] = useState(null);
  const [existente, setExistente] = useState(null);
  const [datos, setDatos] = useState(VACIO);
  const [respuestas, setRespuestas] = useState({});
  const [fotos, setFotos] = useState([]);
  const [errores, setErrores] = useState({});
  const [error, setError] = useState("");
  const [guardando, setGuardando] = useState(false);

  useEffect(() => {
    let vigente = true;
    verificacionDe(fila.id)
      .then(({ guia: g, verificacion: v }) => {
        if (!vigente) return;
        setGuia(g);
        setExistente(v);
        if (v) {
          setDatos({
            fechaVisita: v.fecha_visita,
            tecnico: v.tecnico,
            superficieTrabajada: v.superficie_trabajada,
            plantasEstablecidas: v.plantas_establecidas ?? "",
            sobrevivencia: v.sobrevivencia ?? "",
            observaciones: v.observaciones,
          });
          setRespuestas(v.respuestas ?? {});
        }
      })
      .catch((e) => vigente && setError(e.message));
    return () => {
      vigente = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fila.id]);

  if (!guia) {
    return (
      <section className="app-panel co-editor">
        {error ? <p className="app-aviso app-aviso--alerta" role="alert">{error}</p> : <p role="status">Cargando la lista de verificación...</p>}
      </section>
    );
  }

  const bloqueado = Boolean(guia.bloqueo);
  const previo = resultadoVerificacion({
    superficieTrabajada: datos.superficieTrabajada,
    superficieContratada: guia.superficie_contratada,
    montoAprobado: guia.monto_aprobado,
    respuestas,
    lista: guia.lista,
    minimo: guia.porcentaje_minimo,
  });

  const guardar = async (e) => {
    e.preventDefault();
    const nuevos = validarVerificacion({ datos, respuestas, guia, hoy: hoyISO(), conFotos: fotos.length > 0 || Boolean(existente) });
    setErrores(nuevos);
    if (Object.keys(nuevos).length) return;
    setGuardando(true);
    setError("");
    try {
      const v = await registrarVerificacion(fila.id, { ...datos, respuestas, fotos });
      setExistente(v);
      setFotos([]);
      onGuardada(v);
    } catch (e) {
      setError(e.message);
    } finally {
      setGuardando(false);
    }
  };

  const campo = (nombre) => ({
    id: `vf-${nombre}`,
    value: datos[nombre],
    onChange: (e) => setDatos({ ...datos, [nombre]: e.target.value }),
    "aria-invalid": Boolean(errores[nombre]),
  });
  const Error = ({ de }) => (errores[de] ? <small className="fo-error">{errores[de]}</small> : null);

  return (
    <section className="app-panel co-editor" aria-labelledby="vf-titulo">
      <header className="co-encabezado">
        <div>
          <h2 id="vf-titulo">Verificación final · {fila.folioProyecto}</h2>
          <p className="co-folio">{fila.nombre} · {fila.municipio}</p>
        </div>
        <div className="fo-acciones fo-acciones--junto">
          {existente && <Link className="app-boton" to={`/documento/verificacion/${fila.folio}`}>Acta PDF</Link>}
          <button type="button" className="app-boton" onClick={onCerrar}>Cerrar</button>
        </div>
      </header>

      <dl className="li-resumen co-resumen">
        <div><dt>Superficie contratada</dt><dd>{guia.superficie_contratada ?? "—"} ha</dd></div>
        <div><dt>Término de actividades</dt><dd>{fechaLarga(guia.fecha_limite_actividades)}</dd></div>
        <div><dt>Verificar a más tardar</dt><dd>{fechaLarga(guia.fecha_limite_verificacion)}</dd></div>
      </dl>

      {/* Por qué todavía no (o ya no) se puede verificar, y qué tiene que pasar antes */}
      {bloqueado && <p className="app-aviso app-aviso--alerta" role="status">{guia.bloqueo}</p>}

      <form onSubmit={guardar} noValidate>
        <fieldset disabled={bloqueado || guardando} className="dc-fieldset">
          <div className="fo-campos">
            <div className="app-campo">
              <label htmlFor="vf-fechaVisita">Fecha de la visita</label>
              <input type="date" max={hoyISO()} {...campo("fechaVisita")} />
              <Error de="fechaVisita" />
            </div>
            <div className="app-campo">
              <label htmlFor="vf-tecnico">Personal técnico que verificó</label>
              <input {...campo("tecnico")} />
              <Error de="tecnico" />
            </div>
            <div className="app-campo">
              <label htmlFor="vf-superficieTrabajada">Superficie trabajada (ha)</label>
              <input type="number" min="0" max={guia.superficie_contratada ?? undefined} step="0.01" {...campo("superficieTrabajada")} />
              <small className="dt-ayuda">Solo cuenta lo trabajado dentro de los polígonos dictaminados (RO 8.1.8 j).</small>
              <Error de="superficieTrabajada" />
            </div>
            <div className="app-campo">
              <label htmlFor="vf-plantasEstablecidas">Plantas establecidas (opcional)</label>
              <input type="number" min="0" step="1" {...campo("plantasEstablecidas")} />
            </div>
            <div className="app-campo">
              <label htmlFor="vf-sobrevivencia">Sobrevivencia (%, opcional)</label>
              <input type="number" min="0" max="100" step="0.01" {...campo("sobrevivencia")} />
              <Error de="sobrevivencia" />
            </div>
          </div>

          <fieldset className="dt-tabla">
            <legend>Lista de verificación (RO 10.1 t y u)</legend>
            <ol className="dt-criterios">
              {guia.lista.map((c, i) => {
                const valor = respuestas[c.clave];
                return (
                  <li key={c.clave} className={`dt-criterio ${typeof valor !== "boolean" ? "dt-criterio--pendiente" : ""}`}>
                    <span className="dt-numero">{i + 1}</span>
                    <span className="dt-texto">
                      {c.texto}
                      <span className="dt-marca dt-marca--gris">{c.fundamento}</span>
                    </span>
                    <span className="dt-opciones" role="radiogroup" aria-label={c.texto}>
                      {[true, false].map((opcion) => (
                        <label key={String(opcion)} className="dt-opcion">
                          <input
                            type="radio"
                            name={`vf-${c.clave}`}
                            checked={valor === opcion}
                            onChange={() => setRespuestas({ ...respuestas, [c.clave]: opcion })}
                          />
                          {opcion ? "Sí" : "No"}
                        </label>
                      ))}
                    </span>
                  </li>
                );
              })}
            </ol>
          </fieldset>
          <Error de="respuestas" />

          {/* Vista previa del cálculo que hará Django */}
          {previo && (
            <div className="dt-resultado" aria-live="polite">
              <p>
                {previo.porcentaje}% de la superficie contratada → <strong>{RESULTADO[previo.resultado][0]}</strong>.
              </p>
              <p>
                {previo.resultado === "INCUMPLIMIENTO"
                  ? `Menos del ${guia.porcentaje_minimo}% o un "No" en la lista: no se aceptan ajustes (RO 8.1.9 c num. 4). ` +
                    "La segunda ministración no se paga."
                  : `Apoyo final: ${pesos(previo.montoFinal)} de ${pesos(guia.monto_aprobado)} aprobados.`}
              </p>
            </div>
          )}

          <div className="fo-campos">
            <div className="app-campo fo-ancho">
              <label htmlFor="vf-fotos">
                Fotografías de la verificación (JPG o PNG){existente ? `, ya hay ${existente.evidencias.length}; puedes agregar más` : ""}
              </label>
              <ZonaArchivo id="vf-fotos" archivos={fotos} accept=".jpg,.jpeg,.png" multiple onCambiar={setFotos} invalida={Boolean(errores.fotos)} />
              <Error de="fotos" />
            </div>
            <div className="app-campo fo-ancho">
              <label htmlFor="vf-observaciones">Observaciones</label>
              <textarea rows="3" {...campo("observaciones")} />
            </div>
            {/* HU-5.2-01: la Delegación registra y FIRMA la verificación. Firma electrónica simple con huella SHA-256 */}
            <div className="app-campo fo-ancho">
              <label className="vf-firma">
                <input type="checkbox" checked={datos.firmo} onChange={(e) => setDatos({ ...datos, firmo: e.target.checked })} />
                Firmo el acta: declaro que lo capturado es lo que verifiqué en el predio.
              </label>
              <Error de="firmo" />
            </div>
          </div>
        </fieldset>

        {existente && (
          <p className="fo-nota">
            Guardado: {existente.resultado_texto}. Apoyo final {pesos(existente.monto_final)}; segunda ministración{" "}
            {pesos(existente.segunda_ministracion)}.
            {existente.huella && (
              <small className="vf-huella">
                Firmada por {existente.tecnico} el {fechaHora(existente.firmada_en)} · huella SHA-256 {existente.huella}
                {existente.huella_valida ? "" : " · ⚠ los datos cambiaron después de firmar"}
              </small>
            )}
          </p>
        )}
        {error && <p className="app-aviso app-aviso--alerta" role="alert">{error}</p>}
        {!bloqueado && (
          <div className="fo-acciones">
            <button type="button" className="app-boton" onClick={onCerrar} disabled={guardando}>Cancelar</button>
            <button type="submit" className="app-boton app-boton--primario" disabled={guardando}>
              {guardando ? "Guardando..." : existente ? "Guardar corrección" : "Guardar verificación"}
            </button>
          </div>
        )}
      </form>
    </section>
  );
}
