import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useSesion } from "../estado/Sesion";
import "./Ingreso.css";

export default function RegistrarBeneficiario() {
  const { crearCuentaBeneficiario } = useSesion();
  const navegar = useNavigate();
  const [folio, setFolio] = useState("");
  const [correo, setCorreo] = useState("");
  const [clave, setClave] = useState("");
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);

  const enviar = async (evento) => {
    evento.preventDefault();
    setEnviando(true);
    setError("");
    try {
      await crearCuentaBeneficiario({ folio, correo, clave });
      navegar("/estatus", { replace: true });
    } catch (e) {
      setError(e.message);
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="app-pagina ingreso">
      <section className="app-panel ingreso-formulario">
        <h1 className="app-titulo">Registrar beneficiario</h1>
        <p className="app-entrada">
          Crea tu cuenta con el folio de una solicitud que tenga dictamen jurídico favorable.
          El correo debe coincidir con el registrado en la solicitud.
        </p>

        <form onSubmit={enviar}>
          <div className="app-campo">
            <label htmlFor="beneficiario-folio">Folio de solicitud</label>
            <input
              id="beneficiario-folio"
              value={folio}
              onChange={(e) => setFolio(e.target.value.toUpperCase())}
              placeholder="PEG-2026-0001"
              required
              autoComplete="off"
            />
          </div>
          <div className="app-campo">
            <label htmlFor="beneficiario-correo">Correo electrónico</label>
            <input
              id="beneficiario-correo"
              type="email"
              value={correo}
              onChange={(e) => setCorreo(e.target.value)}
              required
              autoComplete="email"
            />
          </div>
          <div className="app-campo">
            <label htmlFor="beneficiario-clave">Contraseña</label>
            <input
              id="beneficiario-clave"
              type="password"
              value={clave}
              onChange={(e) => setClave(e.target.value)}
              required
              minLength={8}
              autoComplete="new-password"
            />
            <small>Mínimo 8 caracteres.</small>
          </div>

          {error && <p className="ingreso-error" role="alert">{error}</p>}

          <button type="submit" className="app-boton app-boton--primario" disabled={enviando}>
            {enviando ? "Creando cuenta..." : "Crear cuenta"}
          </button>
        </form>

        <p className="ingreso-cambio">
          ¿Ya tienes cuenta? <Link className="app-enlace" to="/ingresar">Inicia sesión</Link>
        </p>
      </section>
    </div>
  );
}
