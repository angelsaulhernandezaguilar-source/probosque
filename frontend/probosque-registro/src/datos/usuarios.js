import { DELEGACIONES } from "./catalogos";

// Roles del sistema y qué pantallas ve cada uno.
// La barra de navegación y las rutas protegidas salen de aquí: para dar o quitar
// una pantalla a un rol solo se cambia esta tabla.

export const ROLES = {
  SOLICITANTE: "solicitante",
  DIRECCION: "direccion",
  DELEGACION: "delegacion",
  TECNICO: "tecnico",
  JURIDICO: "juridico",
  COMITE: "comite",
  VIVERO: "vivero", // HU-3.3-01 responsable de entrega de planta
};

export const NOMBRE_ROL = {
  [ROLES.SOLICITANTE]: "Persona solicitante",
  [ROLES.DIRECCION]: "Dirección General",
  [ROLES.DELEGACION]: "Delegación Regional Forestal",
  [ROLES.TECNICO]: "Área Técnica del Programa",
  [ROLES.JURIDICO]: "Unidad Jurídica",
  [ROLES.COMITE]: "Instancia Ejecutora / Comité",
  [ROLES.VIVERO]: "Responsable de entrega de planta",
};

// Pantalla a la que llega cada rol al iniciar sesión
export const INICIO_DE_ROL = {
  [ROLES.SOLICITANTE]: "/estatus",
  [ROLES.DIRECCION]: "/publicar",
  [ROLES.DELEGACION]: "/recepcion",
  [ROLES.TECNICO]: "/dictamen-tecnico",
  [ROLES.JURIDICO]: "/dictamenes",
  [ROLES.COMITE]: "/listados",
  [ROLES.VIVERO]: "/planta",
};

// Secciones de la barra. "roles" vacío = la ve todo el mundo, con o sin sesión.
export const SECCIONES = [
  { a: "/", texto: "Convocatorias", roles: [] },
  { a: "/estatus", texto: "Consultar mi solicitud", roles: [], soloSinSesion: true }, // folio + correo
  { a: "/estatus", texto: "Mis solicitudes", roles: [ROLES.SOLICITANTE] },
  { a: "/publicar", texto: "Publicar", roles: [ROLES.DIRECCION] },
  { a: "/recepcion", texto: "Recepción", roles: [ROLES.DELEGACION] },
  { a: "/dictamen-tecnico", texto: "Dictamen técnico", roles: [ROLES.TECNICO] }, // HU-2.3-01 (por ahora solo MFS)
  { a: "/seguimiento", texto: "Seguimiento", roles: [ROLES.TECNICO] }, // HU-3.2-01 bitácora e inspecciones
  { a: "/dictamenes", texto: "Dictámenes", roles: [ROLES.JURIDICO] },
  { a: "/listados", texto: "Listados", roles: [ROLES.COMITE] },
  { a: "/resultados", texto: "Resultados", roles: [ROLES.COMITE, ROLES.JURIDICO] }, // HU-2.5-01 consulta
  { a: "/contratos", texto: "Contratos", roles: [ROLES.JURIDICO] }, // HU-2.7-01
  { a: "/adhesion", texto: "Contratos de adhesión", roles: [ROLES.COMITE] }, // HU-2.7-01 envío al beneficiario
  { a: "/formalizacion", texto: "Formalización", roles: [ROLES.COMITE] }, // HU-2.8-01 firma y fechas
  { a: "/beneficiarios", texto: "Beneficiarios", roles: [ROLES.COMITE, ROLES.DIRECCION] }, // HU-2.5-01 padrón
  { a: "/planta", texto: "Entrega de planta", roles: [ROLES.VIVERO] }, // HU-3.3-01 vale de salida
];

export const seccionesDe = (usuario) =>
  SECCIONES.filter((s) =>
    s.soloSinSesion ? !usuario : s.roles.length === 0 || (usuario && s.roles.includes(usuario.rol))
  );

// ---------- Cuentas de demostración ----------
// El backend todavía no tiene autenticación (decisión del equipo: DRF sin login).
// Mientras tanto el personal de PROBOSQUE entra con estas cuentas fijas; cuando exista
// /api/login/ solo cambia src/estado/Sesion.jsx.

export const CLAVE_DEMO = "probosque2026";

const aCorreo = (texto) => texto.toLowerCase().replace(/\s+/g, ".");

export const CUENTAS_DEMO = [
  { correo: "direccion@probosque.test", nombre: "Dirección General", rol: ROLES.DIRECCION },
  // Una cuenta por delegación: cada una solo ve los expedientes de sus municipios
  ...DELEGACIONES.map((delegacion) => ({
    correo: `delegacion.${aCorreo(delegacion)}@probosque.test`,
    nombre: `Ventanilla ${delegacion}`,
    rol: ROLES.DELEGACION,
    delegacion,
  })),
  { correo: "tecnico@probosque.test", nombre: "Área Técnica del Programa", rol: ROLES.TECNICO },
  { correo: "juridico@probosque.test", nombre: "Unidad Jurídica", rol: ROLES.JURIDICO },
  { correo: "comite@probosque.test", nombre: "Comité de Admisión", rol: ROLES.COMITE },
  { correo: "vivero@probosque.test", nombre: "Viveros de PROBOSQUE", rol: ROLES.VIVERO },
];

// "Delegación Regional Forestal · Toluca"
export const descripcionDeUsuario = (usuario) =>
  usuario.delegacion ? `${NOMBRE_ROL[usuario.rol]} · ${usuario.delegacion}` : NOMBRE_ROL[usuario.rol];
