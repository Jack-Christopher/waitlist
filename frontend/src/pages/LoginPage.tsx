import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, errorMessage, setToken } from "../api";

export default function LoginPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const body = await api.login(email, password);
      setToken(body.access_token);
      navigate("/host");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="page login-page">
      <header className="guest-header">
        <p className="eyebrow">Anfitrión</p>
        <h1>Entrar</h1>
        <p className="guest-sub">Gestión de cola y reporte</p>
      </header>

      <form className="card" onSubmit={onSubmit}>
        <label htmlFor="email">Correo</label>
        <input
          id="email"
          type="email"
          autoComplete="username"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <label htmlFor="password">Contraseña</label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
        {error ? <p className="error">{error}</p> : null}
        <div className="actions">
          <button type="submit" className="btn-block" disabled={busy}>
            {busy ? "Entrando…" : "Entrar"}
          </button>
        </div>
      </form>

      <p className="host-login-link">
        <Link to="/join/demo">Ir al formulario público</Link>
      </p>
    </main>
  );
}
