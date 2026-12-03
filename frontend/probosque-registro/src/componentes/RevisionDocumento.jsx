// Checklist de un documento: "Documento en orden" o "Documento incorrecto".
// Las dos casillas se excluyen: marcar una desmarca la otra. Si es incorrecto aparece una caja
// de texto para anotar qué está mal.
// "valor" = { estado: "correcto" | "incorrecto" | undefined, observaciones: "" }
export default function RevisionDocumento({ nombre, valor = {}, onCambiar }) {
  const marcar = (estado, marcado) =>
    onCambiar({ ...valor, estado: marcado ? estado : undefined });

  return (
    <div className="ps-documento-revision">
      <label>
        <input
          type="checkbox"
          checked={valor.estado === "correcto"}
          onChange={(e) => marcar("correcto", e.target.checked)}
        />
        Documento en orden
      </label>
      <label>
        <input
          type="checkbox"
          checked={valor.estado === "incorrecto"}
          onChange={(e) => marcar("incorrecto", e.target.checked)}
        />
        Documento incorrecto
      </label>
      {valor.estado === "incorrecto" && (
        <textarea
          className="ps-documento-observaciones"
          aria-label={`Observaciones de ${nombre}`}
          placeholder="Observaciones"
          value={valor.observaciones ?? ""}
          onChange={(e) => onCambiar({ ...valor, observaciones: e.target.value })}
        />
      )}
    </div>
  );
}

// ¿Hay algún documento marcado como incorrecto?
export const hayIncorrectos = (revision) => Object.values(revision).some((r) => r.estado === "incorrecto");

// Texto con los documentos incorrectos y sus observaciones, uno por línea:
// "- INE.pdf: está vencida". Se manda al backend junto con el rechazo o el dictamen.
export const resumenIncorrectos = (documentos = [], revision) =>
  documentos
    .filter((doc) => revision[doc.id]?.estado === "incorrecto")
    .map((doc) => `- ${doc.nombre}: ${revision[doc.id].observaciones?.trim() || "sin observaciones"}`)
    .join("\n");
