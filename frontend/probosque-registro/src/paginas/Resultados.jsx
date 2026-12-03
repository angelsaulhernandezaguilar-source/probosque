import { useState } from "react";
import { Link } from "react-router-dom";
import { ESTADOS, nombrePrograma } from "../datos/catalogos";
import { ROLES } from "../datos/usuarios";
import { useAlmacen } from "../estado/Almacen";
import { leerContratos } from "../estado/contratos";
import { leerListado } from "../estado/listados";
import { useSesion } from "../estado/Sesion";
import { ETIQUETA_CONTRATO, estadoContrato } from "../utilidades/contratos";
import { fechaLarga, pesos } from "../utilidades/reglas";
import {
  ETIQUETA_RESULTADO_FINAL,
  filtrarResultados,
  RESULTADO_FINAL,
  resultadosDe,
} from "../utilidades/resultados";
import "./Listados.css"; // misma tabla y mismo resumen que los listados del Comité
import "./Resultados.css";

const TONO = {
  [RESULTADO_FINAL.ESPERA]: "app-etiqueta--alerta",
  [RESULTADO_FINAL.RECHAZADA]: "app-etiqueta--negativa",
};

const FILTROS = [
  ["", "Todas"],
  [RESULTADO_FINAL.APROBADA, "Aprobadas"],
  [RESULTADO_FINAL.ESPERA, "En espera"],
  [RESULTADO_FINAL.RECHAZADA, "Rechazadas"],
];

// HU-2.5-01 · Consulta de solicitudes aprobadas, en espera o rechazadas.
// Solo consulta: las aprobadas y en espera salen del listado definitivo que aprobó el Comité
// (pantalla Listados) y las rechazadas, de los dictámenes desfavorables.
export default function Resultados() {
  const { solicitudes, convocatorias, cargando } = useAlmacen();
  const { usuario } = useSesion();
  const [resultado, setResultado] = useState("");
  const [programa, setPrograma] = useState("");
  const [texto, setTexto] = useState("");

  const todas = resultadosDe(convocatorias, solicitudes, leerListado);
  const filas = filtrarResultados(todas, { resultado, programa, texto });
  const contratos = leerContratos();
  const cuenta = (tipo) => todas.filter((f) => f.resultado === tipo).length;
  // Con dictamen favorable, pero su convocatoria todavía no tiene listado definitivo aprobado
  const conResultado = new Set(todas.map((f) => f.id));
  const sinListado = solicitudes.filter(
    (s) => s.estado === ESTADOS.JURIDICO_FAVORABLE && !conResultado.has(s.id)
  ).length;
  const programas = [...new Set(convocatorias.map((c) => c.programa))];
  const esJuridico = usuario.rol === ROLES.JURIDICO;

  if (cargando && convocatorias.length === 0) {
    return <p className="app-aviso app-aviso--suelto" role="status">Cargando solicitudes...</p>;
  }

  return (
    <div className="app-pagina">
      <h1 className="app-titulo">Resultados de las solicitudes</h1>
      <p className="app-entrada">
        Consulta qué solicitudes quedaron aprobadas, en lista de espera o rechazadas. Las aprobadas ya tienen
        folio de proyecto y pasan a la elaboración de su contrato.
      </p>

      <dl className="li-resumen re-resumen">
        <div><dt>Con resultado</dt><dd>{todas.length}</dd></div>
        <div className="li-resumen--disponible"><dt>Aprobadas</dt><dd>{cuenta(RESULTADO_FINAL.APROBADA)}</dd></div>
        <div><dt>En espera</dt><dd>{cuenta(RESULTADO_FINAL.ESPERA)}</dd></div>
        <div><dt>Rechazadas</dt><dd>{cuenta(RESULTADO_FINAL.RECHAZADA)}</dd></div>
      </dl>

      <div className="re-filtros">
        <div className="re-botones" role="group" aria-label="Filtrar por resultado">
          {FILTROS.map(([valor, etiqueta]) => (
            <button
              key={etiqueta}
              type="button"
              className={`app-boton ${resultado === valor ? "app-boton--primario" : ""}`}
              aria-pressed={resultado === valor}
              onClick={() => setResultado(valor)}
            >
              {etiqueta}
            </button>
          ))}
        </div>
        <div className="app-campo">
          <label htmlFor="re-programa">Programa</label>
          <select id="re-programa" value={programa} onChange={(e) => setPrograma(e.target.value)}>
            <option value="">Todos los programas</option>
            {programas.map((p) => (
              <option key={p} value={p}>{nombrePrograma(p)}</option>
            ))}
          </select>
        </div>
        <div className="app-campo">
          <label htmlFor="re-texto">Buscar</label>
          <input
            id="re-texto"
            type="search"
            placeholder="Folio o nombre"
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
          />
        </div>
      </div>

      {filas.length === 0 ? (
        <p className="app-vacio">
          {todas.length === 0
            ? "Todavía no hay solicitudes con resultado. Aparecen cuando el Comité aprueba un listado definitivo o cuando hay un dictamen desfavorable."
            : "Ninguna solicitud coincide con los filtros."}
        </p>
      ) : (
        <div className="li-tabla-caja">
          <table className="li-tabla">
            <thead>
              <tr>
                <th scope="col">Folio</th>
                <th scope="col">Solicitante</th>
                <th scope="col">Programa</th>
                <th scope="col">Resultado</th>
                <th scope="col">Fecha</th>
                <th scope="col" className="li-numero">Monto del apoyo</th>
                <th scope="col">Folio de proyecto</th>
                <th scope="col">Contrato</th>
              </tr>
            </thead>
            <tbody>
              {filas.map((f) => {
                const aprobada = f.resultado === RESULTADO_FINAL.APROBADA;
                const contrato = ETIQUETA_CONTRATO[estadoContrato(contratos[f.id])];
                return (
                  <tr key={f.id}>
                    <td className="li-folio">{f.folio}</td>
                    <td>
                      {f.nombre}
                      {f.municipio && <small>{f.municipio}</small>}
                    </td>
                    <td>{nombrePrograma(f.programa)} {f.ejercicio}</td>
                    <td>
                      <span className={`app-etiqueta ${TONO[f.resultado] ?? ""}`}>
                        {ETIQUETA_RESULTADO_FINAL[f.resultado]}
                      </span>
                    </td>
                    <td className="li-folio">{fechaLarga(f.fecha) || "—"}</td>
                    <td className="li-numero">
                      {f.monto === null ? "—" : f.monto > 0 ? pesos(f.monto) : "Solo planta"}
                    </td>
                    <td className="li-folio">{f.folioProyecto || "—"}</td>
                    <td className="li-folio">
                      {!aprobada ? "—" : esJuridico ? <Link to={`/contratos?folio=${f.folio}`}>{contrato}</Link> : contrato}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {sinListado > 0 && (
        <p className="li-nota">
          {sinListado === 1 ? "1 solicitud tiene" : `${sinListado} solicitudes tienen`} dictamen favorable y
          {sinListado === 1 ? " espera" : " esperan"} a que el Comité apruebe el listado definitivo de su convocatoria.
        </p>
      )}
      <p className="li-nota">
        Prototipo: los listados aprobados y los contratos se guardan en este navegador mientras el backend no
        tenga esos modelos.
      </p>
    </div>
  );
}
