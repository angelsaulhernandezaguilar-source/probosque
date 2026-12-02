// Contratos de adhesión (HU-2.7-01) guardados en este navegador, igual que los listados del Comité.
// El backend todavía no tiene el modelo Contrato: cuando exista /api/contratos/ estas funciones
// se cambian por llamadas a la API (como en Almacen.jsx) y las pantallas no se enteran.

const LLAVE = "probosque.contratos";

// { [idSolicitud]: { superficie, fundamento, generadoEl, validadoEl } }
export const leerContratos = () => {
  try {
    return JSON.parse(localStorage.getItem(LLAVE)) ?? {};
  } catch {
    return {};
  }
};

export function guardarContrato(solicitudId, contrato) {
  localStorage.setItem(LLAVE, JSON.stringify({ ...leerContratos(), [solicitudId]: contrato }));
}
