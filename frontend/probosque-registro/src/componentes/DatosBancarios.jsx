import { useEffect, useState } from "react";
import { useAlmacen } from "../estado/Almacen";
import { fechaLarga, validarClabe } from "../utilidades/reglas";
import ZonaArchivo from "./ZonaArchivo";
import "./DatosBancarios.css";

// HU-2.9-01 · La persona beneficiaria captura su CLABE, titular y banco, y adjunta la carátula de su
// estado de cuenta, para recibir el apoyo. Aparece en "Mis solicitudes" cuando el Comité ya la aprobó.
// Si ya los capturó, muestra el resumen con un botón para corregirlos.
const VACIO = { clabe: "", titular: "", banco: "" };
const soloDigitos = (texto) => texto.replace(/\D/g, "");

export default function DatosBancarios() {
  const { leerCuentaBancaria, guardarCuentaBancaria } = useAlmacen();
  const [cuenta, setCuenta] = useState(undefined); // undefined = cargando · null = aún no captura
  const [editando, setEditando] = useState(false);
  const [datos, setDatos] = useState(VACIO);
  const [archivo, setArchivo] = useState([]); // lista de File, como la usa ZonaArchivo
  const [errores, setErrores] = useState({});
  const [error, setError] = useState("");
  const [guardando, setGuardando] = useState(false);

  useEffect(() => {
    let vigente = true;
    leerCuentaBancaria()
      .then((c) => vigente && setCuenta(c))
      .catch((e) => vigente && (setCuenta(null), setError(e.message)));
    return () => {
      vigente = false;
    };
    // Solo al abrir la pantalla
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const abrirFormulario = () => {
    setDatos(cuenta ? { clabe: cuenta.clabe, titular: cuenta.titular, banco: cuenta.banco } : VACIO);
    setArchivo([]);
    setErrores({});
    setError("");
    setEditando(true);
  };

  // Las mismas reglas que Django; el backend las vuelve a revisar
  const revisar = () => {
    const nuevos = {};
    if (!validarClabe(datos.clabe)) nuevos.clabe = "La CLABE debe tener 18 dígitos y un dígito de control válido.";
    if (!datos.titular.trim()) nuevos.titular = "Escribe el nombre del titular de la cuenta.";
    if (!cuenta && archivo.length === 0) nuevos.estadoCuenta = "Adjunta la carátula de tu estado de cuenta.";
    setErrores(nuevos);
    return Object.keys(nuevos).length === 0;
  };

  const guardar = async (e) => {
    e.preventDefault();
    if (!revisar()) return;
    setGuardando(true);
    setError("");
    try {
      setCuenta(await guardarCuentaBancaria({ ...datos, estadoCuenta: archivo[0] ?? null }));
      setEditando(false);
    } catch (e) {
      setError(e.message);
    } finally {
      setGuardando(false);
    }
  };

  if (cuenta === undefined) return <p className="app-aviso" role="status">Cargando tus datos bancarios...</p>;

  const formulario = editando || !cuenta;

  return (
    <section className={`app-panel db ${cuenta ? "" : "db--pendiente"}`} aria-labelledby="db-titulo">
      <h2 id="db-titulo" className="app-subtitulo">Datos bancarios</h2>

      {!formulario && (
        <>
          <p className="db-nota">
            El apoyo se depositará en esta cuenta. Capturada el {fechaLarga(cuenta.registradaEl)}.
          </p>
          <dl className="app-datos">
            <dt>Titular</dt>
            <dd>{cuenta.titular}</dd>
            <dt>CLABE</dt>
            <dd className="db-clabe">{cuenta.clabe}</dd>
            <dt>Banco</dt>
            <dd>{cuenta.banco || "Sin capturar"}</dd>
            <dt>Estado de cuenta</dt>
            <dd>
              <a href={cuenta.estadoCuentaUrl} target="_blank" rel="noreferrer">{cuenta.estadoCuentaNombre}</a>
            </dd>
          </dl>
          <button type="button" className="app-boton" onClick={abrirFormulario}>Corregir datos bancarios</button>
        </>
      )}

      {formulario && (
        <form onSubmit={guardar} noValidate>
          <p className="db-nota">
            {cuenta
              ? "Corrige lo que haga falta. Si no adjuntas otro estado de cuenta, se conserva el anterior."
              : "El Comité aprobó tu solicitud. Para recibir el apoyo, captura la cuenta donde se depositará y adjunta la carátula de tu estado de cuenta."}
          </p>

          <div className="db-campos">
            <div className="app-campo">
              <label htmlFor="db-titular">Titular de la cuenta</label>
              <input
                id="db-titular"
                value={datos.titular}
                onChange={(e) => setDatos({ ...datos, titular: e.target.value })}
                aria-invalid={Boolean(errores.titular)}
              />
              {errores.titular && <small className="db-error">{errores.titular}</small>}
            </div>
            <div className="app-campo">
              <label htmlFor="db-banco">Banco</label>
              <input
                id="db-banco"
                value={datos.banco}
                onChange={(e) => setDatos({ ...datos, banco: e.target.value })}
              />
            </div>
            <div className="app-campo db-ancho">
              <label htmlFor="db-clabe">CLABE interbancaria (18 dígitos)</label>
              <input
                id="db-clabe"
                inputMode="numeric"
                value={datos.clabe}
                // Sin maxLength: contaría los espacios de "0021 8000 ..." al pegarla del estado de cuenta.
                // Primero se quitan los espacios y luego se corta a 18 dígitos.
                onChange={(e) => setDatos({ ...datos, clabe: soloDigitos(e.target.value).slice(0, 18) })}
                aria-invalid={Boolean(errores.clabe)}
              />
              <small>{datos.clabe.length}/18 dígitos</small>
              {errores.clabe && <small className="db-error">{errores.clabe}</small>}
            </div>
            <div className="app-campo db-ancho">
              <label htmlFor="db-estado-cuenta">Carátula del estado de cuenta (PDF, JPG o PNG)</label>
              <ZonaArchivo
                id="db-estado-cuenta"
                archivos={archivo}
                accept=".pdf,.jpg,.jpeg,.png"
                invalida={Boolean(errores.estadoCuenta)}
                texto={cuenta ? `Actual: ${cuenta.estadoCuentaNombre}. Arrastra otro para reemplazarlo` : undefined}
                onCambiar={setArchivo}
              />
              {errores.estadoCuenta && <small className="db-error">{errores.estadoCuenta}</small>}
            </div>
          </div>

          {error && <p className="app-aviso app-aviso--alerta" role="alert">{error}</p>}

          <div className="db-acciones">
            {cuenta && (
              <button type="button" className="app-boton" onClick={() => setEditando(false)} disabled={guardando}>
                Cancelar
              </button>
            )}
            <button type="submit" className="app-boton app-boton--primario" disabled={guardando}>
              {guardando ? "Guardando..." : "Guardar datos bancarios"}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
