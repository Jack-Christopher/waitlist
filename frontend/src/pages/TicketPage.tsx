import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ACTIVE_GUEST_STATUSES,
  api,
  clearGuestToken,
  errorMessage,
  guestPollMs,
  Ticket,
} from "../api";

const TERMINAL_STATUSES = new Set(["cancelled", "on_the_way", "no_show"]);

function terminalMessage(ticket: Ticket, restaurantName: string): string {
  if (ticket.status === "on_the_way") {
    return "Gracias por confirmar. Te esperamos en la mesa.";
  }
  if (ticket.status === "cancelled") {
    return "Saliste de la cola.";
  }
  if (ticket.status === "no_show") {
    return `No confirmaste a tiempo y perdiste el turno en ${restaurantName}.`;
  }
  return "";
}

export default function TicketPage() {
  const { token = "" } = useParams();
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [restaurantName, setRestaurantName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const next = await api.ticket(token);
      setTicket(next);
      setError(null);
      const slug = next.restaurant_slug;
      if (slug) {
        const info = await api.restaurant(slug);
        setRestaurantName(info.name);
      }
      if (slug && !ACTIVE_GUEST_STATUSES.has(next.status)) {
        clearGuestToken(slug);
      }
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    const intervalMs = guestPollMs(ticket);
    const id = window.setInterval(() => void load(), intervalMs);
    return () => window.clearInterval(id);
  }, [load, ticket?.position, ticket?.status]);

  async function run(action: () => Promise<Ticket>) {
    setBusy(true);
    try {
      const next = await action();
      setTicket(next);
      setError(null);
      const slug = next.restaurant_slug;
      if (slug && !ACTIVE_GUEST_STATUSES.has(next.status)) {
        clearGuestToken(slug);
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  const slug = ticket?.restaurant_slug ?? "demo";
  const showFormLink = ticket && TERMINAL_STATUSES.has(ticket.status);
  const isCalled = ticket?.status === "called";
  const isWaiting = ticket?.status === "waiting";
  const isTerminal = ticket && TERMINAL_STATUSES.has(ticket.status);
  const eta = ticket?.eta_minutes;

  return (
    <main className="page">
      <header className="guest-header">
        <p className="eyebrow">Tu turno</p>
        {restaurantName ? <h1>{restaurantName}</h1> : <h1>Cargando…</h1>}
      </header>

      {ticket ? (
        <>
          {isCalled ? (
            <section className="turn-called">
              <div className="notice-bubble">
                ¡{ticket.display_name}, tu mesa en {restaurantName || "el restaurante"} está lista!
                Tienes 10 minutos para acercarte a la entrada.
              </div>
              {error ? <p className="error">{error}</p> : null}
              <div className="actions">
                <button
                  type="button"
                  className="btn-outline-accent btn-block"
                  disabled={busy}
                  onClick={() => void run(() => api.confirm(token))}
                >
                  Voy en camino
                </button>
                {ticket.can_cancel ? (
                  <button
                    type="button"
                    className="secondary btn-block"
                    disabled={busy}
                    onClick={() => void run(() => api.cancel(token))}
                  >
                    Ya no voy
                  </button>
                ) : null}
              </div>
            </section>
          ) : null}

          {isWaiting && ticket.position !== null && ticket.position > 0 ? (
            <section className="turn-waiting">
              <p className="turn-label">Estás en el puesto</p>
              <p key={ticket.position} className="position">
                {ticket.position}
              </p>
              {eta !== null && eta !== undefined ? (
                <div className="eta-block">
                  <p>Tiempo estimado</p>
                  <strong>≈ {eta} min</strong>
                  <div className="progress-track">
                    <div
                      className="progress-fill"
                      style={{ width: `${Math.min(95, Math.max(8, 100 - ticket.position * 12))}%` }}
                    />
                  </div>
                </div>
              ) : null}
              <p className="turn-hint">Te avisaremos aquí cuando te toque.</p>
              {error ? <p className="error">{error}</p> : null}
              {ticket.can_cancel ? (
                <button
                  type="button"
                  className="secondary btn-block"
                  disabled={busy}
                  onClick={() => void run(() => api.cancel(token))}
                >
                  Ya no voy
                </button>
              ) : null}
            </section>
          ) : null}

          {isTerminal ? (
            <section className="turn-terminal card">
              <p>{terminalMessage(ticket, restaurantName)}</p>
              {error ? <p className="error">{error}</p> : null}
            </section>
          ) : null}
        </>
      ) : error ? (
        <p className="error">{error}</p>
      ) : (
        <p className="muted">Cargando tu turno…</p>
      )}

      {showFormLink ? (
        <p className="footer-link">
          <Link to={`/join/${slug}`}>Volver al formulario</Link>
        </p>
      ) : null}
    </main>
  );
}
