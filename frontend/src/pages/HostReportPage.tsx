import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { api, errorMessage, Report } from "../api";
import type { HostOutletContext } from "./HostLayout";

function formatReportDay(isoDate: string): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  const date = new Date(y, m - 1, d);
  return new Intl.DateTimeFormat("es", {
    weekday: "long",
    day: "numeric",
    month: "long",
  }).format(date);
}

function capitalizeFirst(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export default function HostReportPage() {
  const { restaurantName } = useOutletContext<HostOutletContext>();
  const [day, setDay] = useState(() => new Date().toISOString().slice(0, 10));
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .report(day)
      .then((data) => {
        if (!cancelled) {
          setReport(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) setError(errorMessage(err));
      });
    return () => {
      cancelled = true;
    };
  }, [day]);

  return (
    <section className="report-header">
      <h1>{capitalizeFirst(formatReportDay(day))}</h1>
      <p className="guest-sub">
        {restaurantName} · cierre del día
      </p>

      <div className="report-date-picker">
        <label htmlFor="day">Fecha</label>
        <input id="day" type="date" value={day} onChange={(e) => setDay(e.target.value)} />
      </div>

      {error ? <p className="error">{error}</p> : null}

      {report ? (
        <div className="report-list" style={{ marginTop: "1.25rem" }}>
          <div className="report-row">
            <span>Se unieron</span>
            <strong>{report.joined}</strong>
          </div>
          <div className="report-row">
            <span>Se sentaron</span>
            <strong>{report.seated}</strong>
          </div>
          <div className="report-row">
            <span>Se fueron sin sentarse</span>
            <strong className={report.left_without_sitting > 0 ? "warn" : undefined}>
              {report.left_without_sitting}
            </strong>
          </div>
          <div className="report-row">
            <span>No vinieron al ser llamados</span>
            <strong>{report.no_shows}</strong>
          </div>
          <div className="report-row">
            <span>Espera media</span>
            <strong>{report.avg_wait_minutes !== null ? `${report.avg_wait_minutes} min` : "—"}</strong>
          </div>
        </div>
      ) : null}
    </section>
  );
}
