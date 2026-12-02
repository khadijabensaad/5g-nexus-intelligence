import { useState } from "react";
import { api, qs } from "../lib/api";
import { useAsync } from "../lib/live";
import { Icon } from "../components/Icon";
import { Button, Empty, ErrorNote, More, Panel, Segmented, Stats } from "../components/ui";
import { BarChart, LineChart, Legend } from "../components/charts";
import { SLICES, SLICE_COLOR, fmt } from "../lib/format";

const KINDS = [
  { value: "metrics", label: "Mesures réseau" },
  { value: "ue", label: "Profils de terminaux" },
  { value: "traffic", label: "Trafic" },
  { value: "slice_config", label: "Configurations de slices" },
];
const COL_LABEL = { latency_ms: "Latence", jitter_ms: "Gigue", throughput_mbps: "Débit", demand_mbps: "Demande", packet_loss_pct: "Pertes",
  rsrp_dbm: "RSRP", sinr_db: "SINR", speed_mps: "Vitesse", cpu_pct: "CPU", mem_pct: "Mémoire" };

// densités -> part des mesures (%) par intervalle : plus lisible qu'une densité brute
const toShare = (h) => {
  const w = h.length > 1 ? h[1].x - h[0].x : 1;
  return h.map((b) => ({ label: fmt(b.x, 1), real: b.real * w * 100, synthetic: b.synthetic * w * 100 }));
};

export default function Generative() {
  const [kind, setKind] = useState("metrics");
  const [n, setN] = useState(3000);
  const [mix, setMix] = useState({ eMBB: 0.5, URLLC: 0.2, mMTC: 0.3 });
  const [res, setRes] = useState(null);
  const [col, setCol] = useState("latency_ms");
  const a = useAsync();
  const gen = () => a.run(async () => setRes(await api.post("/api/generative/generate", { kind, n: kind === "slice_config" ? 3 : n, slice_mix: mix, capacity_mbps: 1200 })));
  const v = res?.validation;
  const cols = res?.preview?.length ? Object.keys(res.preview[0]).filter((c) => c !== "source").slice(0, 10) : [];

  return (
    <div className="stack">
      <Panel>
        <div className="filters">
          <Segmented value={kind} options={KINDS} onChange={(k) => { setKind(k); setRes(null); }} />
          {kind !== "slice_config" && <label className="field">Nombre<input type="number" className="w-sm" min="1" max="100000" value={n} onChange={(e) => setN(Number(e.target.value))} /></label>}
          <div className="spacer" />
          <Button variant="primary" icon="generative" onClick={gen} disabled={a.busy}>{a.busy ? "Génération…" : "Générer"}</Button>
          {res && <a className="btn" href={api.url("/api/generative/export" + qs({ kind }))} download><Icon name="download" size={16} />{kind === "slice_config" ? "JSON" : "CSV"}</a>}
        </div>
        {kind !== "slice_config" && (
          <div style={{ marginTop: 12 }}>
            <More label="Répartition des slices">
              <div className="cols-3" style={{ maxWidth: 640 }}>
                {SLICES.map((s) => (
                  <label key={s} className="field"><span><span style={{ color: SLICE_COLOR[s] }}>●</span> {s} · {Math.round(mix[s] * 100)} %</span>
                    <input type="range" min="0" max="1" step="0.05" value={mix[s]} onChange={(e) => setMix({ ...mix, [s]: Number(e.target.value) })} /></label>
                ))}
              </div>
            </More>
          </div>
        )}
      </Panel>
      <ErrorNote error={a.error} />

      {!res && !a.busy && (
        <Panel><Empty title="Prêt à générer">
          Les mesures sont produites par une copule gaussienne apprise sur le dataset de référence, puis contrôlées (bornes, cohérence débit/demande)
          et comparées statistiquement. Les configurations de slices sont validées mais jamais appliquées automatiquement.
        </Empty></Panel>
      )}

      {res?.kind === "metrics" && (
        <>
          <Stats items={[
            { label: "Verdict", value: <span style={{ fontSize: 20, color: v.verdict === "VALIDÉ" ? "var(--ok)" : "var(--warn)" }}>{v.verdict === "VALIDÉ" ? "Validé" : "À améliorer"}</span>, foot: `${fmt(res.n, 0)} lignes générées` },
            { label: "Écart de distribution (KS)", value: fmt(v.mean_ks, 3), hint: "Test de Kolmogorov-Smirnov moyen : < 0,10 attendu" },
            { label: "Écart des corrélations", value: fmt(v.corr_mean_abs_error, 3), hint: "Différence moyenne entre matrices de corrélation : < 0,10 attendu" },
            { label: "Valeurs corrigées", value: fmt(res.constraint_corrections, 0), foot: `doublons ${fmt(v.duplicate_rate * 100, 2)} %` },
          ]} />
          <div className="split">
            <Panel title={`Distribution · ${COL_LABEL[col] || col}`} sub="Part des mesures par intervalle (%), référence comparée aux données générées" actions={
              <select value={col} onChange={(e) => setCol(e.target.value)} aria-label="Colonne">{Object.keys(res.histograms).map((c) => <option key={c} value={c}>{COL_LABEL[c] || c}</option>)}</select>}>
              <BarChart data={toShare(res.histograms[col])} height={240} unit="%"
                series={[{ key: "real", label: "Référence", color: "#C3CBD8" }, { key: "synthetic", label: "Généré", color: "#2456D8" }]} />
              <div style={{ marginTop: 8 }}><Legend series={[{ key: "r", label: "Référence", color: "#C3CBD8" }, { key: "s", label: "Généré", color: "#2456D8" }]} /></div>
            </Panel>
            <Panel title="Test par colonne" flush>
              <table className="table"><thead><tr><th>Colonne</th><th className="r">KS</th><th className="r">Moy. réf.</th><th className="r">Moy. gén.</th></tr></thead>
                <tbody>{Object.entries(v.columns).map(([c, x]) => (
                  <tr key={c} className={`click ${c === col ? "sel" : ""}`} onClick={() => setCol(c)}>
                    <td>{COL_LABEL[c] || c}</td><td className="r"><span className={`tag ${x.ks_stat < 0.1 ? "ok" : "warn"}`}>{fmt(x.ks_stat, 3)}</span></td>
                    <td className="r">{fmt(x.real_mean, 2)}</td><td className="r">{fmt(x.synth_mean, 2)}</td></tr>
                ))}</tbody></table>
            </Panel>
          </div>
        </>
      )}

      {res?.kind === "traffic" && (
        <Panel title="Demande générée par slice" sub="Somme des terminaux générés, en Mbps">
          <LineChart data={res.series} x="t_s" formatX={(t) => `${t} s`} unit="Mbps" height={240}
            series={SLICES.map((s) => ({ key: s, label: s, color: SLICE_COLOR[s] }))} />
        </Panel>
      )}

      {res?.kind === "ue" && (
        <Panel title="Profils générés" sub={`${res.n} terminaux`}>
          <div className="row tight">{res.summary.map((s, i) => <span key={i} className="chip"><span className="dot" style={{ color: SLICE_COLOR[s.slice_type] }} />{s.slice_type} · {s.mobility} <b>{s.n}</b></span>)}</div>
        </Panel>
      )}

      {res?.kind === "slice_config" && (
        <div className="cols-3">
          {res.configs.map((c) => (
            <Panel key={c.variant} title={`Variante ${c.variant}`} actions={<span className={`tag ${c.validation.valid ? "ok" : "crit"}`}>{c.validation.valid ? "Valide" : "Invalide"}</span>} flush>
              <table className="table"><thead><tr><th>Slice</th><th>SST</th><th>5QI</th><th className="r">AMBR DL</th><th className="r">GBR</th></tr></thead>
                <tbody>{c.slices.map((s) => (
                  <tr key={s.slice_type}><td><span style={{ color: SLICE_COLOR[s.slice_type] }}>●</span> {s.slice_type}</td><td>{s.sst}</td><td>{s["5qi"]}</td>
                    <td className="r">{s.session_ambr.downlink}</td><td className="r">{fmt(s.gbr_dl_mbps, 0)}</td></tr>))}</tbody></table>
              {[...c.validation.errors, ...c.validation.warnings].map((e, i) => <div key={i} className="note" style={{ margin: "10px 14px" }}>{e}</div>)}
            </Panel>
          ))}
        </div>
      )}

      {res?.preview && (
        <Panel title="Aperçu" sub="50 premières lignes · source generated_ai" flush>
          <div className="scroll" style={{ maxHeight: 360 }}>
            <table className="table">
              <thead><tr>{cols.map((c) => <th key={c}>{COL_LABEL[c] || c}</th>)}</tr></thead>
              <tbody>{res.preview.slice(0, 50).map((r, i) => <tr key={i}>{cols.map((c) => <td key={c}>{typeof r[c] === "number" ? fmt(r[c], 2) : String(r[c])}</td>)}</tr>)}</tbody>
            </table>
          </div>
        </Panel>
      )}
    </div>
  );
}
