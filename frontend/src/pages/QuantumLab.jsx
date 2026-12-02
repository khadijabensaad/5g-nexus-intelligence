import { useState } from "react";
import { api } from "../lib/api";
import { useAsync } from "../lib/live";
import { Button, Empty, ErrorNote, More, Panel, Stats } from "../components/ui";
import { LineChart, StackBar } from "../components/charts";
import { SLICES, SLICE_COLOR, fmt } from "../lib/format";

const NAME = { classical_exhaustive: "Exhaustif (optimum)", classical_greedy: "Glouton", simulated_annealing_qubo: "Recuit simulé (QUBO)" };
const label = (s) => NAME[s] || s.replace("qaoa_simulated_p", "QAOA simulé, p = ");

export default function QuantumLab() {
  const [p, setP] = useState({ demand_mbps: { eMBB: 140, URLLC: 60, mMTC: 20 }, capacity_mbps: 250, block_mbps: 50, p_layers: 2 });
  const [res, setRes] = useState(null);
  const a = useAsync();
  const run = () => a.run(async () => setRes(await api.post("/api/quantum/compare", p)));
  const r = res?.results || [];
  const qaoa = r.find((x) => x.solver.startsWith("qaoa"));
  const Q = res?.problem?.qubo_matrix || [];
  const qmax = Math.max(1, ...Q.flat().map((v) => Math.abs(v)));
  const num = (path, v) => {
    const n = { ...p, demand_mbps: { ...p.demand_mbps } };
    if (path.length === 2) n.demand_mbps[path[1]] = v; else n[path[0]] = v;
    setP(n);
  };

  return (
    <div className="stack">
      <Panel title="Problème" sub="Répartir des blocs de ressources entre les slices, sous contrainte de capacité">
        <div className="filters">
          {SLICES.map((s) => (
            <label key={s} className="field"><span><span style={{ color: SLICE_COLOR[s] }}>●</span> Demande {s} (Mbps)</span>
              <input type="number" className="w-sm" value={p.demand_mbps[s]} onChange={(e) => num(["d", s], Number(e.target.value))} /></label>
          ))}
          <label className="field">Capacité (Mbps)<input type="number" className="w-sm" value={p.capacity_mbps} onChange={(e) => num(["capacity_mbps"], Number(e.target.value))} /></label>
          <label className="field">Taille d'un bloc<input type="number" className="w-sm" value={p.block_mbps} onChange={(e) => num(["block_mbps"], Number(e.target.value))} /></label>
          <label className="field">Couches QAOA<input type="number" className="w-sm" min="1" max="5" value={p.p_layers} onChange={(e) => num(["p_layers"], Number(e.target.value))} /></label>
          <div className="spacer" />
          <Button variant="primary" icon="play" onClick={run} disabled={a.busy}>{a.busy ? "Calcul…" : "Comparer les solveurs"}</Button>
        </div>
      </Panel>
      <ErrorNote error={a.error} />

      {!res ? (
        <Panel><Empty title="Quatre solveurs, un même problème">
          Formulation QUBO résolue par recherche exhaustive, glouton, recuit simulé et QAOA simulé (vecteur d'état).
          Sur un problème de cette taille, le classique reste plus rapide : la comparaison est volontairement honnête.
        </Empty></Panel>
      ) : (
        <>
          <Stats items={[
            { label: "Qubits", value: res.problem.n_qubits, foot: `${res.problem.capacity_blocks} blocs de ${res.problem.block_mbps} Mbps` },
            { label: "QAOA atteint l'optimum", value: qaoa?.gap_to_optimum_pct === 0 ? "Oui" : `Écart ${fmt(qaoa?.gap_to_optimum_pct, 1)} %` },
            { label: "Probabilité de l'état optimal", value: fmt((qaoa?.optimal_state_probability || 0) * 100, 2), unit: "%" },
            { label: "Temps QAOA / exhaustif", value: fmt((qaoa?.time_ms || 0) / Math.max(r[0]?.time_ms || 1e-3, 1e-3), 0), unit: "×", foot: "simulation classique du circuit" },
          ]} />
          <Panel title="Allocation proposée par chaque solveur" sub="Barre = capacité totale ; couleur = slice" flush>
            <table className="table">
              <thead><tr><th>Solveur</th><th style={{ width: "36%" }}>Répartition</th><th className="r">Utilité</th><th className="r">Écart</th><th className="r">Temps</th><th>Contraintes</th></tr></thead>
              <tbody>{r.map((x) => (
                <tr key={x.solver}>
                  <td><b style={{ fontWeight: 500 }}>{label(x.solver)}</b></td>
                  <td><StackBar parts={SLICES.map((s) => ({ key: s, label: s, value: x.allocation_mbps[s], color: SLICE_COLOR[s] }))} total={res.problem.capacity_blocks * res.problem.block_mbps} />
                    <div className="xs muted" style={{ marginTop: 4 }}>{SLICES.map((s) => `${s} ${x.allocation_blocks[s]}`).join(" · ")}</div></td>
                  <td className="r">{fmt(x.utility, 2)}</td><td className="r">{fmt(x.gap_to_optimum_pct, 1)} %</td><td className="r">{fmt(x.time_ms, 1)} ms</td>
                  <td>{x.feasible ? <span className="tag ok">Respectées</span> : <span className="tag crit">Violées</span>}</td>
                </tr>
              ))}</tbody>
            </table>
          </Panel>
          <div className="cols-2">
            <More label="Convergence de QAOA">
              <Panel>
                <LineChart data={(qaoa?.convergence || []).map((v, i) => ({ i, v }))} x="i" yMin={0} yMax={1} height={200}
                  series={[{ key: "v", label: "Coût normalisé", color: "#7357E8" }]} />
                <div className="xs muted">{qaoa?.optimizer_evaluations} évaluations · {qaoa?.restarts} redémarrages · {qaoa?.shots} mesures</div>
              </Panel>
            </More>
            <More label={`Matrice QUBO (${Q.length} × ${Q.length})`}>
              <Panel>
                <div style={{ display: "grid", gridTemplateColumns: `repeat(${Q.length || 1}, 1fr)`, gap: 2, maxWidth: 320 }}>
                  {Q.flat().map((v, i) => (
                    <div key={i} title={fmt(v, 2)} style={{ aspectRatio: "1", borderRadius: 2,
                      background: v === 0 ? "#F1F3F7" : v > 0 ? `rgba(210,59,59,${0.15 + (0.8 * Math.abs(v)) / qmax})` : `rgba(36,86,216,${0.15 + (0.8 * Math.abs(v)) / qmax})` }} />
                  ))}
                </div>
                <div className="xs muted" style={{ marginTop: 8 }}>Bleu : gain d'utilité · rouge : pénalité de capacité (P = {fmt(res.problem.penalty, 1)})</div>
              </Panel>
            </More>
          </div>
        </>
      )}
    </div>
  );
}
