import { DELEGACIONES } from "./catalogos";

// Roles del sistema y qué pantallas ve cada uno.
// La barra de navegación y las rutas protegidas salen de aquí: para dar o quitar
// una pantalla a un rol solo se cambia esta tabla.

export const ROLES = {
  SOLICITANTE: "solicitante",
  DIRECCION: "direccion",
  DELEGACION: "delegacion",
  CAMPO: "campo", // HU-2.2-02 (y HU-5.2-01 cuando entre el módulo 5): personal técnico de la Delegación que visita los predios
  TECNICO: "tecnico",
  JURIDICO: "juridico",
  COMITE: "comite", // Secretaría Técnica del Comité (Instancia Ejecutora): listados, contratos y pagos
  PRESIDENTE: "presidente", // Presidencia del Comité: consulta resultados, beneficiarios y pagos (el cierre, HU-5.1-01, llega con el módulo 5)
  VIVERO: "vivero", // HU-3.3-01 responsable de entrega de planta
  SERVICIOS: "servicios", // HU-4.1-02 Departamento de Servicios Ambientales
  FINANZAS: "finanzas", // HU-4.1-03 Dirección de Administración, Finanzas y de Gestión Documental
  CONTROL: "control", // Órgano Interno de Control (RO 9.4.1 d num. 3): solo consulta el expediente completo (cuenta del profesor)
};

export const NOMBRE_ROL = {
  [ROLES.SOLICITANTE]: "Persona solicitante",
  [ROLES.DIRECCION]: "Dirección General",
  [ROLES.DELEGACION]: "Delegación Regional Forestal",
  [ROLES.CAMPO]: "Técnico de campo · Delegación Regional",
  [ROLES.TECNICO]: "Área Técnica del Programa",
  [ROLES.JURIDICO]: "Unidad Jurídica",
  [ROLES.COMITE]: "Instancia Ejecutora / Comité",
  [ROLES.PRESIDENTE]: "Presidencia del Comité",
  [ROLES.VIVERO]: "Responsable de entrega de planta",
  [ROLES.SERVICIOS]: "Departamento de Servicios Ambientales",
  [ROLES.FINANZAS]: "Dirección de Administración y Finanzas",
  [ROLES.CONTROL]: "Órgano Interno de Control (consulta)",
};

// Pantalla a la que llega cada rol al iniciar sesión
export const INICIO_DE_ROL = {
  [ROLES.SOLICITANTE]: "/estatus",
  [ROLES.DIRECCION]: "/publicar",
  [ROLES.DELEGACION]: "/recepcion",
  [ROLES.CAMPO]: "/diagnostico",
  [ROLES.TECNICO]: "/dictamen-tecnico",
  [ROLES.JURIDICO]: "/dictamenes",
  [ROLES.COMITE]: "/listados",
  [ROLES.PRESIDENTE]: "/resultados",
  [ROLES.VIVERO]: "/planta",
  [ROLES.SERVICIOS]: "/solicitudes-cheque",
  [ROLES.FINANZAS]: "/pagos",
  [ROLES.CONTROL]: "/expedientes",
};

// Quién abre el expediente completo: todos los roles que agregan un dictamen, documento o evidencia al
// expediente. Quedan fuera la persona beneficiaria (ve lo suyo en "Mis solicitudes") y la Presidencia del
// Comité, que solo consulta resultados sin generar documentos. Dirección General y el Órgano Interno de Control
// entran como supervisión. Qué carpetas abre cada rol dentro del expediente: utilidades/carpetas.js.
export const ROLES_EXPEDIENTE = [
  ROLES.DELEGACION, ROLES.CAMPO, ROLES.TECNICO, ROLES.JURIDICO, ROLES.COMITE,
  ROLES.DIRECCION, ROLES.VIVERO, ROLES.SERVICIOS, ROLES.FINANZAS, ROLES.CONTROL,
];
export const puedeVerExpediente = (usuario) => Boolean(usuario && ROLES_EXPEDIENTE.includes(usuario.rol));

// Secciones de la barra. "roles" vacío = la ve todo el mundo, con o sin sesión.
export const SECCIONES = [
  { a: "/", texto: "Convocatorias", roles: [] },
  { a: "/estatus", texto: "Consultar mi solicitud", roles: [], soloSinSesion: true }, // folio + correo
  { a: "/estatus", texto: "Mis solicitudes", roles: [ROLES.SOLICITANTE] },
  { a: "/publicar", texto: "Publicar", roles: [ROLES.DIRECCION] },
  { a: "/recepcion", texto: "Recepción", roles: [ROLES.DELEGACION] },
  { a: "/diagnostico", texto: "Visitas de campo", roles: [ROLES.CAMPO] }, // HU-2.2-01 Diagnóstico Técnico (RHF)
  { a: "/dictamen-tecnico", texto: "Dictamen técnico", roles: [ROLES.TECNICO] }, // HU-2.3-01 (MFS y RHF)
  { a: "/seguimiento", texto: "Seguimiento", roles: [ROLES.TECNICO] }, // HU-3.2-01 bitácora e inspecciones
  { a: "/dictamenes", texto: "Dictámenes", roles: [ROLES.JURIDICO] },
  { a: "/lista-oficial", texto: "Lista oficial", roles: [], soloSinSesion: true }, // HU-2.6-01 pública
  { a: "/listados", texto: "Listados", roles: [ROLES.COMITE] },
  { a: "/resultados", texto: "Resultados", roles: [ROLES.COMITE, ROLES.JURIDICO, ROLES.PRESIDENTE] }, // HU-2.5-01 consulta
  { a: "/contratos", texto: "Contratos", roles: [ROLES.JURIDICO] }, // HU-2.7-01
  { a: "/adhesion", texto: "Contratos de adhesión", roles: [ROLES.COMITE] }, // HU-2.7-01 envío al beneficiario
  { a: "/formalizacion", texto: "Formalización", roles: [ROLES.COMITE] }, // HU-2.8-01 firma y fechas
  { a: "/beneficiarios", texto: "Beneficiarios", roles: [ROLES.COMITE, ROLES.DIRECCION, ROLES.PRESIDENTE] }, // HU-2.5-01
  { a: "/planta", texto: "Entrega de planta", roles: [ROLES.VIVERO] }, // HU-3.3-01 vale de salida
  // Módulo 4 · Finanzas
  { a: "/ministraciones", texto: "Ministraciones", roles: [ROLES.COMITE] }, // HU-4.1-01 esquema de pago
  { a: "/solicitudes-cheque", texto: "Solicitudes de cheque", roles: [ROLES.SERVICIOS] }, // HU-4.1-02 soportes
  { a: "/pagos", texto: "Pagos", roles: [ROLES.FINANZAS] }, // HU-4.1-03 cheque o depósito
  { a: "/nomina", texto: "Nómina", roles: [ROLES.FINANZAS, ROLES.PRESIDENTE] }, // ministraciones como nómina
  { a: "/pagos-disponibles", texto: "Pagos disponibles", roles: [ROLES.DELEGACION] }, // HU-4.1-04 aviso
  { a: "/reintegros", texto: "Reintegros", roles: [ROLES.JURIDICO] }, // HU-4.2-01
  { a: "/expedientes", texto: "Expedientes", roles: ROLES_EXPEDIENTE }, // consulta del expediente completo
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
  // Personal técnico de campo: también uno por delegación (solo visita los predios de sus municipios)
  ...DELEGACIONES.map((delegacion) => ({
    correo: `campo.${aCorreo(delegacion)}@probosque.test`,
    nombre: `Técnico de campo ${delegacion}`,
    rol: ROLES.CAMPO,
    delegacion,
  })),
  { correo: "tecnico@probosque.test", nombre: "Área Técnica del Programa", rol: ROLES.TECNICO },
  { correo: "juridico@probosque.test", nombre: "Unidad Jurídica", rol: ROLES.JURIDICO },
  { correo: "comite@probosque.test", nombre: "Secretaría Técnica del Comité", rol: ROLES.COMITE },
  // Comité de Admisión (CASPEG): Secretaría Técnica (arriba) y Presidencia. Las HU no piden vocales.
  { correo: "presidente@probosque.test", nombre: "Presidencia del Comité", rol: ROLES.PRESIDENTE },
  { correo: "vivero@probosque.test", nombre: "Viveros de PROBOSQUE", rol: ROLES.VIVERO },
  { correo: "servicios@probosque.test", nombre: "Departamento de Servicios Ambientales", rol: ROLES.SERVICIOS },
  { correo: "finanzas@probosque.test", nombre: "Dirección de Administración y Finanzas", rol: ROLES.FINANZAS },
  // Consulta de solo lectura: todas las carpetas de todos los expedientes (pensada para el profesor)
  { correo: "control@probosque.test", nombre: "Órgano Interno de Control", rol: ROLES.CONTROL },
];

// "Delegación Regional Forestal · Toluca"
export const descripcionDeUsuario = (usuario) =>
  usuario.delegacion ? `${NOMBRE_ROL[usuario.rol]} · ${usuario.delegacion}` : NOMBRE_ROL[usuario.rol];
