import { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { api, setToken } from "../api";

export type HostOutletContext = {
  restaurantName: string;
};

export default function HostLayout() {
  const navigate = useNavigate();
  const [ready, setReady] = useState(false);
  const [restaurantName, setRestaurantName] = useState("");

  useEffect(() => {
    api
      .me()
      .then((me) => {
        setRestaurantName(me.restaurant_name);
        setReady(true);
      })
      .catch(() => {
        setToken(null);
        navigate("/login", { replace: true });
      });
  }, [navigate]);

  if (!ready) {
    return (
      <main className="page page--host">
        <p className="muted">Cargando…</p>
      </main>
    );
  }

  return (
    <main className="page page--host">
      <header className="host-shell-header">
        <div>
          <p className="eyebrow">Anfitrión</p>
          <h1>{restaurantName}</h1>
        </div>
        <nav className="host-nav">
          <NavLink to="/host" end>
            Cola
          </NavLink>
          <NavLink to="/host/report">Reporte</NavLink>
          <button
            type="button"
            className="secondary"
            onClick={() => {
              setToken(null);
              navigate("/login");
            }}
          >
            Salir
          </button>
        </nav>
      </header>
      <Outlet context={{ restaurantName } satisfies HostOutletContext} />
    </main>
  );
}
