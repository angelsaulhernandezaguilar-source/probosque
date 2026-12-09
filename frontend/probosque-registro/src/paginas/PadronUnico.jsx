import { useEffect, useState } from "react";
import { nombrePrograma } from "../datos/catalogos";
import { useAlmacen } from "../estado/Almacen";
import { descargarTexto, padronCsv } from "../utilidades/cierre";
import { beneficiariosDe } from "../utilidades/contratos";
import { fechaLarga, hoyISO, pesos } from "../utilidades/reglas";
import "./Listados.css";
import "./Contratos.css";
import "./Formalizacion.css";
import "./Cierre.css";

// HU-5.3-01 · Envío de datos finales al Padrón Único del Gobierno del Estado de México (Instancia Ejecutora).
// Solo van los expedientes concluidos satisfactoriamente (HU-5.1-01). Se exportan en CSV con las columnas
// del padrón y Django registra la fecha del envío, para no mandar dos veces a la misma persona.
export default function PadronUnico() {
  const { solicitudes, convocatorias, cargando, leerCierre, registrarEnvioPadron } = useAlmacen();
  const [cierres, setCierres] = useState(null); // null = cargando
  const [enviando, setEnviando] = useState(false);
  const [aviso, setAviso] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let vigente = true;
    leerCierre()
      .then((d) => vigente && setCierres(d.cierres))
      .catch((e) => vigente && (setCierres({}), setError(e.message)));
    return () => {
      vigente = false;
    };
    // Solo al abrir la pantalla
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if ((cargando && convocatorias.length === 0) || cierres === null) {
    return <p className="app-aviso app-aviso--suelto" role="status">Cargando expedientes concluidos...</p>;
  }

  const filas = beneficiariosDe(convocatorias, solicitudes)
    .filter((f) => cierres[f.id]?.resultado === "CONCLUIDO")
    .map((f) => ({ ...f, cierre: cierres[f.id] }));
  const pendientes = filas.filter((f) => !f.cierre.padronEnviadoEl);

  // Una fila del archivo del padrón
  const renglon = (f) => ({
    folio_proyecto: f.folioProyecto,
    folio_solicitud: f.folio,
    tipo_persona: f.solicitud.respuestas?.tipoPersona ?? "",
    nombre: f.solicitud.respuestas?.razonSocial || f.nombre,
    municipio: f.municipio,
    delegacion: f.delegacion,
    programa: nombrePrograma(f.programa),
    ejercicio: f.ejercicio,
    monto_aprobado: Number(f.monto || 0).toFixed(2),
    fecha_conclusion: f.cierre.cerradoEl,
  });

  const exportarPendientes = async () => {
    setEnviando(true);
    setAviso("");
    setError("");
    try {
      // Primero se registra en Django; si falla, no se descarga un archivo que no quedó registrado
      const enviados = await registrarEnvioPadron(pendientes.map((f) => f.id));
      descargarTexto(padronCsv(pendientes.map(renglon)), `Padron_Unico_PROBOSQUE_${hoyISO()}.csv`);
      setCierres((antes) => ({ ...antes, ...Object.fromEntries(enviados.map((c) => [c.solicitud, c])) }));
      setAviso(`Se exportaron ${enviados.length} persona(s) beneficiaria(s) al archivo del Padrón Único.`);
    } catch (e) {
      setError(e.message);
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="app-pagina">
      <h1 className="app-titulo">Padrón Único</h1>
      <p className="app-entrada">
        Exporta los datos finales de las personas beneficiarias que concluyeron satisfactoriamente el programa,
        en el archivo para el Padrón Único del Gobierno del Estado de México. Cada exportación queda registrada.
      </p>

      {error && <p className="app-aviso app-aviso--alerta" role="alert">{error}</p>}
      {aviso && <p className="app-aviso" role="status">{aviso}</p>}

      {filas.length === 0 ? (
        <p className="app-vacio">
          Todavía no hay expedientes concluidos. Aparecen aquí cuando la Instancia Ejecutora concluye el proyecto en
          "Cierre de expedientes".
        </p>
      ) : (
        <>
          <dl className="li-resumen co-resumen">
            <div><dt>Concluidos</dt><dd>{filas.length}</dd></div>
            <div><dt>Por enviar</dt><dd>{pendientes.length}</dd></div>
            <div className="li-resumen--disponible"><dt>En el padrón</dt><dd>{filas.length - pendientes.length}</dd></div>
          </dl>

          <div className="fo-acciones ci-acciones-padron">
            <button
              type="button"
              className="app-boton"
              onClick={() => descargarTexto(padronCsv(filas.map(renglon)), `Padron_Unico_PROBOSQUE_completo_${hoyISO()}.csv`)}
            >
              Descargar todos (CSV)
            </button>
            <button type="button" className="app-boton app-boton--primario" disabled={enviando || pendientes.length === 0} onClick={exportarPendientes}>
              {enviando ? "Exportando..." : `Exportar ${pendientes.length} pendiente(s) y registrar envío`}
            </button>
          </div>

          <div className="li-tabla-caja">
            <table className="li-tabla">
              <thead>
                <tr>
                  <th scope="col">Folio de proyecto</th>
                  <th scope="col">Beneficiario</th>
                  <th scope="col">Programa</th>
                  <th scope="col" className="li-numero">Monto aprobado</th>
                  <th scope="col">Concluido el</th>
                  <th scope="col">Padrón Único</th>
                </tr>
              </thead>
              <tbody>
                {filas.map((f) => (
                  <tr key={f.id}>
                    <td className="li-folio">{f.folioProyecto}<small>{f.folio}</small></td>
                    <td>{f.nombre}<small>{f.municipio} · {f.delegacion}</small></td>
                    <td>{nombrePrograma(f.programa)} {f.ejercicio}</td>
                    <td className="li-numero">{Number(f.monto) > 0 ? pesos(Number(f.monto)) : "Solo planta"}</td>
                    <td>{fechaLarga(f.cierre.cerradoEl)}</td>
                    <td>
                      {f.cierre.padronEnviadoEl ? (
                        <span className="app-etiqueta">Enviado el {fechaLarga(f.cierre.padronEnviadoEl)}</span>
                      ) : (
                        <span className="app-etiqueta app-etiqueta--alerta">Por enviar</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
