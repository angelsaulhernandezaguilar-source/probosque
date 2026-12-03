import { useState } from "react";
import { nombrePrograma } from "../datos/catalogos";
import { useAlmacen } from "../estado/Almacen";
import { leerContratos } from "../estado/contratos";
import { leerListado } from "../estado/listados";
import { contratoParaEnviar, listasParaContrato } from "../utilidades/contratos";
import { contratoDe } from "../utilidades/documentos";
import { descargarPdf, pdfComoArchivo } from "../utilidades/pdf";
import { fechaLarga, hoyISO, pesos } from "../utilidades/reglas";
import { resultadosDe } from "../utilidades/resultados";
import "./Listados.css"; // misma tabla que los listados del Comité
import "./Contratos.css";

// HU-2.7-01 · Contratos de adhesión (Comité de Admisión).
// Muestra las solicitudes aceptadas en ventanilla, con dictamen jurídico favorable y aprobadas en el
// listado definitivo. Cada una tiene un botón que genera su contrato en PDF y lo manda al correo del
// beneficiario junto con la notificación de que ya forma parte del programa.
export default function ContratosAdhesion() {
  const { solicitudes, convocatorias, cargando, enviarContrato } = useAlmacen();
  const [trabajando, setTrabajando] = useState(null); // id de la fila que está generando o enviando
  const [aviso, setAviso] = useState(null); // { texto, error }

  const filas = listasParaContrato(resultadosDe(convocatorias, solicitudes, leerListado), solicitudes);
  const enviados = filas.filter((f) => f.envio).length;

  // El mismo modelo de documento sirve para descargar y para enviar: así lo que se ve es lo que llega
  const documentoDe = (f) =>
    contratoDe({
      solicitud: f.solicitud,
      convocatoria: convocatorias.find((c) => c.id === f.convocatoriaId),
      resultado: f,
      contrato: contratoParaEnviar(f, f.solicitud, leerContratos()[f.id], hoyISO()),
      conValidacion: false,
    });

  const ejecutar = async (f, accion) => {
    setTrabajando(f.id);
    setAviso(null);
    try {
      await accion();
    } catch (error) {
      setAviso({ texto: `${f.folioProyecto}: ${error.message}`, error: true });
    } finally {
      setTrabajando(null);
    }
  };

  const enviar = (f) =>
    ejecutar(f, async () => {
      const documento = documentoDe(f);
      const archivo = await pdfComoArchivo(documento);
      await enviarContrato(f.id, archivo, documento.folio, f.folioProyecto);
      setAviso({
        texto: `${f.folioProyecto}: contrato ${documento.folio} enviado a ${f.solicitud.correo} con la notificación de alta en el programa.`,
      });
    });

  if (cargando && convocatorias.length === 0) {
    return <p className="app-aviso app-aviso--suelto" role="status">Cargando solicitudes...</p>;
  }

  return (
    <div className="app-pagina">
      <h1 className="app-titulo">Contratos de adhesión</h1>
      <p className="app-entrada">
        Solicitudes aceptadas en ventanilla, con dictamen jurídico favorable y aprobadas en el listado definitivo.
        Al generar el contrato se crea el PDF conforme a las Reglas de Operación del programa y se envía al correo
        del beneficiario, junto con la notificación de que ya forma parte del programa.
      </p>

      {aviso && (
        <p className={`app-aviso ${aviso.error ? "app-aviso--alerta" : ""}`} role="status">{aviso.texto}</p>
      )}

      {filas.length === 0 ? (
        <p className="app-vacio">
          Todavía no hay solicitudes que cumplan las tres condiciones. Aparecen aquí cuando el Comité aprueba el
          listado definitivo de una convocatoria.
        </p>
      ) : (
        <>
          <dl className="li-resumen co-resumen">
            <div><dt>Listas para contrato</dt><dd>{filas.length}</dd></div>
            <div><dt>Por enviar</dt><dd>{filas.length - enviados}</dd></div>
            <div className="li-resumen--disponible"><dt>Enviados</dt><dd>{enviados}</dd></div>
          </dl>

          <div className="li-tabla-caja">
            <table className="li-tabla">
              <thead>
                <tr>
                  <th scope="col">Folio de proyecto</th>
                  <th scope="col">Beneficiario</th>
                  <th scope="col">Requisitos cumplidos</th>
                  <th scope="col" className="li-numero">Monto del apoyo</th>
                  <th scope="col">Contrato</th>
                  <th scope="col"><span className="co-oculto">Acciones</span></th>
                </tr>
              </thead>
              <tbody>
                {filas.map((f) => {
                  const ocupado = trabajando === f.id;
                  return (
                    <tr key={f.id}>
                      <td className="li-folio">
                        {f.folioProyecto}
                        <small>{f.folio}</small>
                      </td>
                      <td>
                        {f.nombre}
                        <small>{nombrePrograma(f.programa)} {f.ejercicio}</small>
                        <small>{f.solicitud.correo}</small>
                      </td>
                      <td>
                        <ul className="co-requisitos">
                          <li>Ventanilla: aceptada el {fechaLarga(f.fechas.ventanilla)}</li>
                          <li>Dictamen jurídico favorable: {fechaLarga(f.fechas.dictamen)}</li>
                          <li>Listado definitivo: {fechaLarga(f.fechas.listado)}</li>
                        </ul>
                      </td>
                      <td className="li-numero">{f.monto > 0 ? pesos(f.monto) : "Solo planta"}</td>
                      <td>
                        {f.envio ? (
                          <span className="app-etiqueta">Enviado el {fechaLarga(f.envio.fecha)}</span>
                        ) : (
                          <span className="app-etiqueta app-etiqueta--cerrada">Sin enviar</span>
                        )}
                      </td>
                      <td className="li-numero">
                        <div className="co-acciones">
                          <button
                            type="button"
                            className={`app-boton ${f.envio ? "" : "app-boton--primario"}`}
                            disabled={trabajando !== null}
                            aria-label={`Generar y enviar el contrato de ${f.folioProyecto}`}
                            onClick={() => enviar(f)}
                          >
                            {ocupado ? "Enviando..." : f.envio ? "Reenviar contrato" : "Generar y enviar contrato"}
                          </button>
                          <button
                            type="button"
                            className="app-enlace"
                            disabled={trabajando !== null}
                            onClick={() => ejecutar(f, () => descargarPdf(documentoDe(f)))}
                          >
                            Descargar PDF
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
      <p className="li-nota">
        El listado definitivo se guarda en este navegador mientras el backend no tenga el modelo de listados: abre
        esta vista en el mismo navegador donde se aprobó el listado.
      </p>
    </div>
  );
}
