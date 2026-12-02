import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { useAsync, usePoll } from "../lib/live";
import { Button, Empty, ErrorNote, Modal, More, Panel, Stats } from "../components/ui";
import { BarChart, Legend, StackBar } from "../components/charts";
import { SLICES, SLICE_COLOR, fmt, pct, time } from "../lib/format";

const SERIES = [
  { key: "current", label: "Allocation actuelle", color: "#C3CBD8" },
  { key: "recommended", label: "Recommandée", color: "#2456D8" },
  { key: "demand", label: "Demande prévue (+30 s)", color: "#0B9BB0", opacity: 0.55 },
];

export default function Optimizer() {
  const [rec, setRec] = useState(null);
  const [sim, setSim] = useState(null);
  const [ask, setAsk] = useState(false);
  const [applied, setApplied] = useState(null);
  const a = useAsync();
  const { data: hist, reload } = usePoll(() => api.get("/api/ai/optimization/history?limit=12"), 0);
  const { data: settings } = usePoll(() => api.get("/api/settings"), 0);

  const recommend = () => a.run(async () => { setSim(null); setApplied(null); setRec(await api.post("/api/ai/optimization/recommend", {})); reload(); });
  useEffect(() => { recommend(); }, []); // eslint-disable-line
  const simulate = () => a.run(async () => setSim(await api.post("/api/ai/optimization/simulate", { allocation_share: rec.allocation_share })));
  const apply = () => a.run(async () => {
    setAsk(false);
    setApplied(await api.post("/api/ai/optimization/apply", { allocation_share: rec.allocation_share, confirm: true }));
    reload();
  });

  const data = SLICES.map((s) => ({ label: s, current: rec?.current_allocation_mbps?.[s], recommended: rec?.allocation_mbps?.[s], demand: rec?.predicted_demand_mbps?.[s] }));
  const ba = sim ? SLICES.filter((s) => sim.before[s]).map((s) => ({ label: s, before: sim.before[s].latency_mean_ms, after: sim.after[s].latency_mean_ms })) : [];
  const realApi = settings?.apply_api_configured;

  return (
    <div className="stack">
      <ErrorNote error={a.error} />
      <Stats items={[
        { label: "Capacité totale", value: fmt(rec?.capacity_mbps, 0), unit: "Mbps", foot: "Somme des gNodeB" },
        { label: "Demande prévue", value: fmt(SLICES.reduce((x, s) => x + (rec?.predicted_demand_mbps?.[s] || 0), 0), 0), unit: "Mbps", foot: rec?.demand_source },
        { label: "Contraintes", value: rec ? (rec.constraints_respected ? "Respectées" : "Violées") : "—", foot: "Capacité, minimum garanti, priorités" },
      ]} />

      <div className="split">
        <Panel title="Répartition par slice" sub="Mbps alloués à chaque slice" actions={<Button size="sm" icon="refresh" onClick={recommend} disabled={a.busy}>Recalculer</Button>}>
          {rec ? <>
            <BarChart data={data} series={SERIES} unit="Mbps" height={250} />
            <div style={{ marginTop: 10 }}><Legend series={SERIES} /></div>
          </> : <Empty>Calcul de la recommandation…</Empty>}
        </Panel>

        <Panel title="Recommandation" sub="Programmation linéaire sur la demande prévue">
          {rec && (
            <div className="stack" style={{ gap: 16 }}>
              {[["Actuelle", rec.current_allocation_share], ["Recommandée", rec.allocation_share]].map(([l, sh]) => (
                <div key={l}>
                  <div className="row between small" style={{ marginBottom: 6 }}><span className="muted">{l}</span>
                    <span className="xs muted num">{SLICES.map((s) => `${s} ${pct(sh?.[s])}`).join("  ")}</span></div>
                  <StackBar parts={SLICES.map((s) => ({ key: s, label: s, value: sh?.[s] || 0, color: SLICE_COLOR[s] }))} total={1} height={12} />
                </div>
              ))}
              <div className="row">
                <Button onClick={simulate} disabled={a.busy}>Simuler</Button>
                <Button variant="primary" onClick={() => setAsk(true)} disabled={a.busy || !sim} title={!sim ? "Simulez d'abord la recommandation" : undefined}>Appliquer…</Button>
              </div>
              {!sim && <div className="xs muted">La simulation dans le jumeau est requise avant d'appliquer.</div>}
              {applied && (
                <div className={applied.applied_to_real_network ? "tag ok" : "tag warn"} style={{ height: "auto", padding: "8px 10px", whiteSpace: "normal" }}>
                  {applied.applied_to_real_network ? "Appliquée au réseau via l'API de l'équipe." : "Appliquée au jumeau uniquement : le réseau réel n'a pas été modifié."}
                </div>
              )}
            </div>
          )}
        </Panel>
      </div>

      {sim && (
        <div className="split">
          <Panel title="Avant / après" sub="Latence moyenne par slice dans le jumeau (même graine, même trafic)">
            <BarChart data={ba} unit="ms" height={220} series={[{ key: "before", label: "Avant", color: "#C3CBD8" }, { key: "after", label: "Après", color: "#2456D8" }]} />
          </Panel>
          <Panel title="Gain estimé" flush>
            <table className="table">
              <thead><tr><th>Slice</th><th className="r">Latence</th><th className="r">Débit</th><th className="r">Objectif manqué</th></tr></thead>
              <tbody>{Object.entries(sim.gain).map(([s, g]) => (
                <tr key={s}>
                  <td><span style={{ color: SLICE_COLOR[s] }}>●</span> {s}</td>
                  <td className="r" style={{ color: g.latency_mean_pct > 0.5 ? "var(--ok)" : g.latency_mean_pct < -0.5 ? "var(--crit)" : undefined }}>{g.latency_mean_pct > 0 ? "−" : g.latency_mean_pct < 0 ? "+" : ""}{fmt(Math.abs(g.latency_mean_pct))} %</td>
                  <td className="r" style={{ color: g.throughput_pct > 0.5 ? "var(--ok)" : g.throughput_pct < -0.5 ? "var(--crit)" : undefined }}>{g.throughput_pct > 0 ? "+" : ""}{fmt(g.throughput_pct)} %</td>
                  <td className="r">{g.sla_violation_delta_pts > 0 ? "+" : ""}{fmt(g.sla_violation_delta_pts)} pts</td>
                </tr>
              ))}</tbody>
            </table>
            <div className="xs muted" style={{ padding: "10px 14px" }}>{sim.setup.n_ue} UE · {sim.setup.steps_s} s simulées · charge ×{fmt(sim.setup.load_factor, 2)}</div>
          </Panel>
        </div>
      )}

      <More label="Journal des décisions">
        <Panel flush>
          <table className="table">
            <thead><tr><th>Heure</th><th>Action</th><th>Allocation</th><th>Réseau réel</th></tr></thead>
            <tbody>{(hist || []).map((h) => {
              let sh = {};
              try { sh = JSON.parse(h.allocation || "{}"); } catch { /* ignoré */ }
              return (
                <tr key={h.id}><td className="muted">{time(h.ts)}</td><td>{h.kind === "apply" ? "Application" : "Recommandation"}</td>
                  <td className="num small">{SLICES.map((s) => `${s} ${pct(sh[s])}`).join("  ")}</td>
                  <td>{h.kind === "apply" ? (h.applied ? <span className="tag ok">oui</span> : <span className="tag neutral">jumeau seulement</span>) : ""}</td></tr>
              );
            })}</tbody>
          </table>
        </Panel>
      </More>

      <Modal open={ask} title="Appliquer cette répartition ?" onClose={() => setAsk(false)}
        actions={<><Button variant="ghost" onClick={() => setAsk(false)}>Annuler</Button><Button variant="primary" onClick={apply}>Appliquer</Button></>}>
        <div className="small stack" style={{ gap: 10 }}>
          {rec && <StackBar parts={SLICES.map((s) => ({ key: s, label: s, value: rec.allocation_share[s], color: SLICE_COLOR[s] }))} total={1} height={12} />}
          <div className="muted">
            {realApi ? "La répartition sera envoyée à l'API autorisée de l'équipe réseau, puis enregistrée sur la blockchain."
              : "Aucune API réseau n'est configurée : seule la simulation du jumeau sera modifiée. L'action sera enregistrée sur la blockchain."}
          </div>
        </div>
      </Modal>
    </div>
  );
}
