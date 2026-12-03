import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useSesion } from "../estado/Sesion";
import "./Ingreso.css";

export default function RegistrarBeneficiario() {
  const { crearCuentaBeneficiario } = useSesion();
  const navegar = useNavigate();
  // El correo de alta trae el enlace /registrar-beneficiario?folio=MFS-2026-0002: el folio llega ya escrito
  const [parametros] = useSearchParams();
  const [folio, setFolio] = useState((parametros.get("folio") ?? "").toUpperCase());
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
          Si el Comité aprobó tu solicitud, te llegó un correo con tu folio. Crea tu cuenta con ese folio y el
          mismo correo que registraste en la solicitud; después inicia sesión con tu correo y contraseña.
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
