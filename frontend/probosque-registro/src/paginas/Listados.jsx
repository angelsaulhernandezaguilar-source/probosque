import { useEffect, useState } from "react";
import { ESTADOS, nombrePrograma, siglasPrograma } from "../datos/catalogos";
import { useAlmacen } from "../estado/Almacen";
import { guardarListado, leerListado } from "../estado/listados";
import {
  asignarPresupuesto,
  ETIQUETA_RESULTADO,
  folioProyecto,
  ordenCronologico,
  RESULTADO,
} from "../utilidades/listados";
import { apoyoDe, fechaLarga, hoyISO, pesos } from "../utilidades/reglas";
import "./Listados.css";

const TONO = {
  [RESULTADO.ESPERA]: "app-etiqueta--alerta",
  [RESULTADO.SIN_MONTO]: "app-etiqueta--cerrada",
};

// Resultado de los correos de alta (folio para crear la cuenta) que manda Django al aprobar
const avisoCorreos = ({ sinCorreo }) =>
  sinCorreo.length === 0
    ? "Se les envió un correo con su folio para crear su cuenta en el sistema."
    : `No se pudo enviar el correo de alta a: ${sinCorreo.join(", ")}. Avísales por otro medio para que creen su cuenta.`;

const nombreDe = (s) =>
  [s.nombres, s.apellidos, s.segundoApellido].filter(Boolean).join(" ") || s.razonSocial || s.folio;

// HU-2.5-01 · Consolidación y aprobación de listados (Instancia Ejecutora y Comité de Admisión).
// 1) Listado preliminar: las solicitudes con dictamen jurídico favorable, en el orden en que llegaron.
// 2) Suficiencia presupuestal: se captura el techo y cada solicitud aprobada le resta su monto;
//    la que ya no alcanza queda en lista de espera.
// 3) Listado definitivo: al aprobarlo, cada solicitud aprobada recibe su folio de proyecto.
export default function Listados() {
  const { solicitudes, convocatorias, cargando, aprobarListado, reabrirListado } = useAlmacen();
  const [aviso, setAviso] = useState(null); // { texto, error }
  const [guardando, setGuardando] = useState(false);
  const [convocatoriaId, setConvocatoriaId] = useState(null);
  const [listado, setListado] = useState({ techo: "", montos: {} });

  const elegir = (id) => {
    setConvocatoriaId(id);
    setListado(leerListado(id));
  };

  // Al cargar se abre la primera convocatoria que ya tiene solicitudes dictaminadas
  useEffect(() => {
    if (convocatoriaId !== null || convocatorias.length === 0) return;
    const conDictamen = convocatorias.find((c) =>
      solicitudes.some(
        (s) => s.convocatoriaId === c.id && [ESTADOS.JURIDICO_FAVORABLE, ESTADOS.BENEFICIARIO].includes(s.estado)
      )
    );
    elegir((conDictamen ?? convocatorias[0]).id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [convocatorias, solicitudes]);

  const cambiar = (parcial) => {
    const nuevo = { ...listado, ...parcial };
    setListado(nuevo);
    guardarListado(convocatoriaId, nuevo);
  };

  const convocatoria = convocatorias.find((c) => c.id === convocatoriaId);
  const delPrograma = solicitudes.filter((s) => s.convocatoriaId === convocatoriaId);
  const rechazadas = delPrograma.filter((s) => s.estado === ESTADOS.NO_FACTIBLE);
  const enTramite = delPrograma.filter(
    (s) => ![ESTADOS.NO_FACTIBLE, ESTADOS.JURIDICO_FAVORABLE, ESTADOS.BENEFICIARIO].includes(s.estado)
  ).length;

  // Listado preliminar: en Plantaciones el monto sale del concepto y la superficie, y en Manejo
  // Forestal Sustentable lo calcula Django con la tabla de las RO (num. 7.2). En esos dos no se puede
  // cambiar; en los demás programas todavía lo captura la Instancia Ejecutora.
  const preliminar = ordenCronologico(delPrograma.filter((s) => s.estado === ESTADOS.JURIDICO_FAVORABLE)).map((s) => {
    const apoyo = apoyoDe(s);
    return {
      id: s.id,
      folio: s.folio,
      nombre: nombreDe(s),
      municipio: s.Municipio_predio,
      registradaEl: s.registradaEl,
      montoCalculado: Boolean(apoyo),
      monto: apoyo ? apoyo.total : listado.montos[s.id] ?? "",
    };
  });

  const aprobado = Boolean(listado.aprobadoEl);
  const calculo = asignarPresupuesto(preliminar, listado.techo);
  // Ya aprobado se muestra lo que se aprobó ese día, aunque después cambien los datos
  const filas = aprobado ? listado.filas : calculo.filas;
  const comprometido = aprobado ? listado.comprometido : calculo.comprometido;
  const disponible = aprobado ? listado.disponible : calculo.disponible;
  const cuenta = (resultado) => filas.filter((f) => f.resultado === resultado).length;
  const faltanMontos = cuenta(RESULTADO.SIN_MONTO) > 0;
  const sinTecho = listado.techo === "" || Number(listado.techo) < 0;

  // Ejecuta una llamada a la API y muestra el resultado o el error
  // exito puede ser un texto o una función que recibe lo que regresó la acción
  const guardarEnBase = async (accion, exito) => {
    setGuardando(true);
    setAviso(null);
    try {
      const resultado = await accion();
      setAviso({ texto: typeof exito === "function" ? exito(resultado) : exito });
      return true;
    } catch (error) {
      setAviso({ texto: `No se guardó: ${error.message}`, error: true });
      return false;
    } finally {
      setGuardando(false);
    }
  };

  // Las aprobadas de un listado ya con folios → cuerpo de POST /api/listados/aprobar/
  const aprobadasDe = (filasListado) =>
    filasListado
      .filter((f) => f.resultado === RESULTADO.APROBADA)
      .map((f) => ({ solicitud: f.id, folio_proyecto: f.folioProyecto, monto: Number(f.monto) || 0 }));

  const aprobar = async () => {
    if (!window.confirm("¿Aprobar el listado definitivo? Las solicitudes aprobadas pasarán a ser beneficiarias.")) return;
    let consecutivo = 0;
    const ejercicio = convocatoria.fechaApertura.slice(0, 4);
    const filasDefinitivas = calculo.filas.map((f) => ({
      ...f,
      folioProyecto:
        f.resultado === RESULTADO.APROBADA
          ? folioProyecto(siglasPrograma(convocatoria.programa), ejercicio, ++consecutivo)
          : "",
    }));
    // Primero la base de datos (estado BENEFICIARIO); si falla, el listado sigue como preliminar
    const aprobadas = aprobadasDe(filasDefinitivas);
    const ok =
      aprobadas.length === 0 ||
      (await guardarEnBase(
        () => aprobarListado(convocatoriaId, aprobadas),
        (r) => `Listado aprobado: ${aprobadas.length} solicitud(es) ya son beneficiarias del programa. ${avisoCorreos(r)}`
      ));
    if (!ok) return;
    cambiar({
      aprobadoEl: hoyISO(),
      comprometido: calculo.comprometido,
      disponible: calculo.disponible,
      filas: filasDefinitivas,
    });
  };

  const reabrir = async () => {
    if (!window.confirm("¿Reabrir el listado? Las solicitudes aprobadas dejan de ser beneficiarias y se descartan sus folios de proyecto.")) return;
    const ok = await guardarEnBase(() => reabrirListado(convocatoriaId), "Listado reabierto.");
    if (!ok) return;
    cambiar({ aprobadoEl: null, filas: undefined, comprometido: undefined, disponible: undefined });
  };

  // Listados aprobados antes de que existiera el estado BENEFICIARIO: están aprobados en este navegador,
  // pero sus solicitudes siguen como "Jurídico favorable" en la base. Se pueden registrar con un botón.
  const sinRegistrar = aprobado
    ? aprobadasDe(filas).filter((a) => solicitudes.find((s) => s.id === a.solicitud)?.estado === ESTADOS.JURIDICO_FAVORABLE)
    : [];
  const registrarPendientes = () =>
    guardarEnBase(
      () => aprobarListado(convocatoriaId, sinRegistrar),
      (r) => `${sinRegistrar.length} solicitud(es) registradas como beneficiarias. ${avisoCorreos(r)}`
    );

  if (cargando && convocatorias.length === 0) {
    return <p className="app-aviso app-aviso--suelto" role="status">Cargando solicitudes...</p>;
  }

  return (
    <div className="app-pagina">
      <h1 className="app-titulo">Consolidación y aprobación de listados</h1>
      <p className="app-entrada">
        El listado preliminar reúne las solicitudes con dictamen favorable en el orden en que se recibieron.
        Captura el techo presupuestal: cada solicitud aprobada le resta su monto y las que ya no alcanzan
        quedan en lista de espera.
      </p>

      {convocatorias.length === 0 ? (
        <p className="app-vacio">Todavía no hay convocatorias publicadas.</p>
      ) : (
        <>
          <div className="li-controles">
            <div className="app-campo">
              <label htmlFor="li-convocatoria">Convocatoria</label>
              <select id="li-convocatoria" value={convocatoriaId ?? ""} onChange={(e) => elegir(Number(e.target.value))}>
                {convocatorias.map((c) => (
                  <option key={c.id} value={c.id}>
                    {nombrePrograma(c.programa)} {c.fechaApertura.slice(0, 4)}
                  </option>
                ))}
              </select>
            </div>
            <div className="app-campo">
              <label htmlFor="li-techo">Techo presupuestal (MXN)</label>
              <input
                id="li-techo"
                type="number"
                min="0"
                step="any"
                inputMode="decimal"
                placeholder="Ej. 1500000"
                value={listado.techo}
                disabled={aprobado}
                onChange={(e) => cambiar({ techo: e.target.value })}
              />
            </div>
          </div>

          <dl className="li-resumen" aria-live="polite">
            <div><dt>Techo presupuestal</dt><dd>{pesos(Number(listado.techo) || 0)}</dd></div>
            <div><dt>Comprometido</dt><dd>{pesos(comprometido)}</dd></div>
            <div className="li-resumen--disponible"><dt>Disponible</dt><dd>{pesos(disponible)}</dd></div>
            <div><dt>Aprobadas</dt><dd>{cuenta(RESULTADO.APROBADA)}</dd></div>
            <div><dt>En espera</dt><dd>{cuenta(RESULTADO.ESPERA)}</dd></div>
            <div><dt>Rechazadas</dt><dd>{rechazadas.length}</dd></div>
          </dl>

          {aviso && (
            <p className={`app-aviso ${aviso.error ? "app-aviso--alerta" : ""}`} role="status">{aviso.texto}</p>
          )}

          {aprobado && (
            <p className="app-aviso" role="status">
              Listado definitivo aprobado el {fechaLarga(listado.aprobadoEl)}. Las solicitudes aprobadas ya tienen
              folio de proyecto y son personas beneficiarias.{" "}
              <button type="button" className="app-enlace" disabled={guardando} onClick={reabrir}>Reabrir listado</button>
            </p>
          )}

          {sinRegistrar.length > 0 && (
            <p className="app-aviso app-aviso--alerta" role="status">
              Este listado se aprobó antes de que existiera el estatus de beneficiario: {sinRegistrar.length} solicitud(es)
              aprobadas todavía no están registradas como beneficiarias en la base de datos.{" "}
              <button type="button" className="app-enlace" disabled={guardando} onClick={registrarPendientes}>
                Registrarlas como beneficiarias
              </button>
            </p>
          )}

          <h2 className="app-subtitulo">{aprobado ? "Listado definitivo" : "Listado preliminar"}</h2>
          {filas.length === 0 ? (
            <p className="app-vacio">
              Esta convocatoria todavía no tiene solicitudes con dictamen jurídico favorable.
            </p>
          ) : (
            <div className="li-tabla-caja">
              <table className="li-tabla">
                <thead>
                  <tr>
                    <th scope="col">#</th>
                    <th scope="col">Folio</th>
                    <th scope="col">Solicitante</th>
                    <th scope="col">Recibida</th>
                    <th scope="col" className="li-numero">Monto del apoyo</th>
                    <th scope="col">Resultado</th>
                    <th scope="col" className="li-numero">Presupuesto restante</th>
                    {aprobado && <th scope="col">Folio de proyecto</th>}
                  </tr>
                </thead>
                <tbody>
                  {filas.map((f, i) => (
                    <tr key={f.id}>
                      <td>{i + 1}</td>
                      <td className="li-folio">{f.folio}</td>
                      <td>
                        {f.nombre}
                        {f.municipio && <small>{f.municipio}</small>}
                      </td>
                      <td>{fechaLarga(f.registradaEl)}</td>
                      <td className="li-numero">
                        {aprobado || f.montoCalculado ? (
                          Number(f.monto) > 0 ? pesos(Number(f.monto)) : "Solo planta"
                        ) : (
                          <input
                            type="number"
                            min="0"
                            step="any"
                            inputMode="decimal"
                            aria-label={`Monto del apoyo de ${f.folio}`}
                            placeholder="Monto"
                            value={f.monto}
                            onChange={(e) => cambiar({ montos: { ...listado.montos, [f.id]: e.target.value } })}
                          />
                        )}
                      </td>
                      <td>
                        <span className={`app-etiqueta ${TONO[f.resultado] ?? ""}`}>{ETIQUETA_RESULTADO[f.resultado]}</span>
                      </td>
                      <td className="li-numero">{f.resultado === RESULTADO.SIN_MONTO ? "—" : pesos(f.restante)}</td>
                      {aprobado && <td className="li-folio">{f.folioProyecto || "—"}</td>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {!aprobado && filas.length > 0 && (
            <div className="li-acciones">
              <p>
                {sinTecho
                  ? "Captura el techo presupuestal para asignar el listado."
                  : faltanMontos
                    ? "Captura el monto del apoyo de todas las solicitudes para poder aprobar."
                    : "Revisa la asignación. Al aprobar se generan los folios de proyecto."}
              </p>
              <button
                type="button"
                className="app-boton app-boton--primario"
                disabled={sinTecho || faltanMontos || guardando}
                onClick={aprobar}
              >
                {guardando ? "Guardando..." : "Aprobar listado definitivo"}
              </button>
            </div>
          )}

          <h2 className="app-subtitulo">Rechazadas (no factibles)</h2>
          {rechazadas.length === 0 ? (
            <p className="li-nota">Ninguna solicitud de esta convocatoria tiene dictamen desfavorable.</p>
          ) : (
            <ul className="li-rechazadas">
              {rechazadas.map((s) => (
                <li key={s.id}>
                  <span className="li-folio">{s.folio}</span> {nombreDe(s)}
                  <span className="app-etiqueta app-etiqueta--negativa">Rechazada</span>
                </li>
              ))}
            </ul>
          )}

          {enTramite > 0 && (
            <p className="li-nota">
              {enTramite === 1 ? "1 solicitud sigue" : `${enTramite} solicitudes siguen`} en cotejo o dictamen y
              todavía no {enTramite === 1 ? "entra" : "entran"} al listado.
            </p>
          )}
          <p className="li-nota">
            Prototipo: el techo y el listado aprobado se guardan en este navegador mientras el backend no tenga
            los modelos de presupuesto y listados.
          </p>
        </>
      )}
    </div>
  );
}
