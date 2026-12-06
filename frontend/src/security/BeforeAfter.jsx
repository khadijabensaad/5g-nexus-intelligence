import { motion } from "framer-motion";
import { Term } from "../components/Glossary";
import { fmt } from "../lib/format";
import { EASE } from "../components/ui";

export const METRICS = [
  { k: "latency_ms", label: "Latence", unit: "ms", better: "low", term: "latency", d: 1 },
  { k: "throughput_mbps", label: "Débit", unit: "Mbit/s", better: "high", term: "throughput", d: 0 },
  { k: "loss_pct", label: "Pertes", unit: "%", better: "low", term: "loss", d: 2 },
  { k: "cpu_pct", label: "CPU du cœur", unit: "%", better: "low", term: "cpu", d: 0 },
  { k: "alerts", label: "Alertes", unit: "", better: "low", term: "anomaly_score", d: 0 },
  { k: "suspicious", label: "Trafic suspect", unit: "", better: "low", term: "firewall", d: 1 },
];

/** Avant / après mitigation : trois barres par métrique (référence, attaque, après protection). */
export default function BeforeAfter({ cmp, suspiciousUnit = "Mbit/s", animate = true, compact = false }) {
  if (!cmp?.before || !cmp?.after) return null;
  if (compact) {
    return (
      <table className="table ba-compact">
        <thead><tr><th /><th className="r">Attaque</th><th className="r">Après</th><th className="r">Écart</th></tr></thead>
        <tbody>{METRICS.map((m) => {
          const b = cmp.before[m.k], a = cmp.after[m.k];
          if (b == null || a == null) return null;
          const d = b ? (100 * (a - b)) / Math.abs(b) : null;
          const good = d == null ? null : m.better === "low" ? d < -5 : d > 5;
          const unit = m.k === "suspicious" ? suspiciousUnit : m.unit;
          return (
            <tr key={m.k}><td><Term k={m.term}>{m.label}</Term></td>
              <td className="r num">{fmt(b, m.d)} <span className="muted xs">{unit}</span></td>
              <td className="r num"><b>{fmt(a, m.d)}</b> <span className="muted xs">{unit}</span></td>
              <td className="r">{d != null && Math.abs(d) >= 1 ? <span className={`tag ${good ? "ok" : good === false ? "crit" : "neutral"}`}>{d > 0 ? "+" : ""}{fmt(d, 0)} %</span> : <span className="muted">—</span>}</td></tr>
          );
        })}</tbody>
      </table>
    );
  }
  return (
    <div className="ba-grid">
      {METRICS.map((m, i) => {
        const v = { ref: cmp.baseline?.[m.k], before: cmp.before[m.k], after: cmp.after[m.k] };
        if (v.before == null && v.after == null) return null;
        const max = Math.max(1e-9, ...Object.values(v).filter((x) => x != null));
        const delta = v.before ? (100 * (v.after - v.before)) / Math.abs(v.before) : null;
        const good = delta == null ? null : m.better === "low" ? delta < -5 : delta > 5;
        const unit = m.k === "suspicious" ? suspiciousUnit : m.unit;
        return (
          <div key={m.k} className="ba-card">
            <div className="row between">
              <Term k={m.term}>{m.label}</Term>
              {delta != null && Math.abs(delta) >= 1 && (
                <span className={`tag ${good ? "ok" : good === false ? "crit" : "neutral"}`}>{delta > 0 ? "+" : ""}{fmt(delta, 0)} %</span>
              )}
            </div>
            {[["ref", "Référence", "var(--line-strong)"], ["before", "Attaque", "var(--crit)"], ["after", "Après", "var(--ok)"]].map(([key, lab, col]) => (
              v[key] == null ? null : (
                <div key={key} className="ba-row">
                  <span className="xs muted">{lab}</span>
                  <div className="ba-track">
                    <motion.i style={{ background: col, width: `${Math.max(2, (100 * v[key]) / max)}%` }} initial={animate ? { width: 0 } : false}
                      animate={{ width: `${Math.max(2, (100 * v[key]) / max)}%` }} transition={{ duration: 0.6, delay: animate ? i * 0.05 : 0, ease: EASE }} />
                  </div>
                  <b className="num xs">{fmt(v[key], m.d)}{unit && <span className="muted"> {unit}</span>}</b>
                </div>
              )
            ))}
          </div>
        );
      })}
    </div>
  );
}
