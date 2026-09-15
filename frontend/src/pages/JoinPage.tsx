import { FormEvent, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ACTIVE_GUEST_STATUSES,
  api,
  clearGuestToken,
  errorMessage,
  getDeviceId,
  getGuestToken,
  saveGuestToken,
} from "../api";

const COUNTRY_CODES = [
  { code: "+51", label: "+51" },
  { code: "+52", label: "+52" },
  { code: "+57", label: "+57" },
  { code: "+56", label: "+56" },
  { code: "+54", label: "+54" },
  { code: "+593", label: "+593" },
  { code: "+34", label: "+34" },
  { code: "+1", label: "+1" },
];

function todayLabel(): string {
  return new Intl.DateTimeFormat("es", { weekday: "long" }).format(new Date());
}

export default function JoinPage() {
  const { slug = "demo" } = useParams();
  const navigate = useNavigate();
  const [restaurant, setRestaurant] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [countryCode, setCountryCode] = useState("+51");
  const [nationalNumber, setNationalNumber] = useState("");
  const [partySize, setPartySize] = useState(2);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [checkingSaved, setCheckingSaved] = useState(true);

  useEffect(() => {
    api
      .restaurant(slug)
      .then((data) => setRestaurant(data.name))
      .catch(() => setRestaurant(slug));
  }, [slug]);

  useEffect(() => {
    let cancelled = false;
    const stored = getGuestToken(slug);
    if (!stored) {
      setCheckingSaved(false);
      return;
    }
    api
      .ticket(stored)
      .then((ticket) => {
        if (cancelled) return;
        if (ACTIVE_GUEST_STATUSES.has(ticket.status)) {
          navigate(`/t/${stored}`, { replace: true });
          return;
        }
        clearGuestToken(slug);
        setCheckingSaved(false);
      })
      .catch(() => {
        if (!cancelled) {
          clearGuestToken(slug);
          setCheckingSaved(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [navigate, slug]);

  function changeParty(delta: number) {
    setPartySize((current) => Math.min(20, Math.max(1, current + delta)));
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const ticket = await api.join(slug, {
        display_name: displayName,
        country_code: countryCode,
        national_number: nationalNumber,
        party_size: partySize,
        device_id: getDeviceId(),
      });
      saveGuestToken(slug, ticket.token);
      navigate(`/t/${ticket.token}`);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  if (checkingSaved) {
    return (
      <main className="page">
        <p className="muted">Buscando tu turno guardado…</p>
      </main>
    );
  }

  return (
    <main className="page">
      <header className="guest-header">
        <h1>{restaurant || "…"}</h1>
        <p className="guest-sub">
          Lista de espera · {todayLabel()}
        </p>
      </header>

      <form className="card" onSubmit={onSubmit}>
        <label htmlFor="name">Nombre</label>
        <input
          id="name"
          required
          maxLength={80}
          placeholder="Carla"
          value={displayName}
          onChange={(e) => setDisplayName(e.target.value)}
        />

        <label htmlFor="phone">Teléfono</label>
        <div className="phone-row">
          <select
            id="country"
            value={countryCode}
            onChange={(e) => setCountryCode(e.target.value)}
            aria-label="Código de país"
          >
            {COUNTRY_CODES.map((item) => (
              <option key={item.code} value={item.code}>
                {item.label}
              </option>
            ))}
          </select>
          <input
            id="phone"
            required
            inputMode="tel"
            placeholder="987 654 321"
            value={nationalNumber}
            onChange={(e) => setNationalNumber(e.target.value)}
          />
        </div>

        <label>¿Cuántos son?</label>
        <div className="stepper" aria-label="Cantidad de personas">
          <button type="button" onClick={() => changeParty(-1)} aria-label="Menos personas">
            −
          </button>
          <span>{partySize}</span>
          <button type="button" onClick={() => changeParty(1)} aria-label="Más personas">
            +
          </button>
        </div>

        {error ? <p className="error">{error}</p> : null}
        <div className="actions">
          <button type="submit" className="btn-block" disabled={busy}>
            {busy ? "Guardando…" : "Unirme a la cola"}
          </button>
        </div>
      </form>

      <p className="host-login-link">
        <Link to="/login">Entrar como anfitrión</Link>
      </p>
    </main>
  );
}
