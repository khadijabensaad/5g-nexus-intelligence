import { useState } from "react";
import { api } from "../lib/api";
import { useAsync, useLive, usePoll } from "../lib/live";
import { Button, ErrorNote, KV, Panel, Tabs } from "../components/ui";
import { fmt, time } from "../lib/format";

export default function Settings() {
  const [tab, setTab] = useState("source");
  return (
    <div className="stack">
      <Tabs value={tab} onChange={setTab} tabs={[
        { value: "source", label: "Source de données" }, { value: "models", label: "Modèles" },
        { value: "conn", label: "Connexions" }, { value: "lab", label: "Brancher le réseau réel" }]} />
      {tab === "source" && <SourceTab />}
      {tab === "models" && <ModelsTab />}
      {tab === "conn" && <ConnTab />}
      {tab === "lab" && <LabTab />}
    </div>
  );
}

function SourceTab() {
  const a = useAsync();
  const { data: st, reload } = usePoll(() => api.get("/api/settings"), 4000);
  const set = (source) => a.run(async () => { await api.post("/api/settings/source", { source }); reload(); });
  const real = st?.data_source === "real_5g";
  return (
    <div className="stack" style={{ maxWidth: 880 }}>
      <ErrorNote error={a.error} />
      <div className="choice">
        <button className={!real ? "on" : ""} onClick={() => set("synthetic_demo")} aria-pressed={!real}>
          <span className="row tight"><span className="dot" style={{ color: "var(--warn)" }} /><b>Démonstration</b></span>
          <span className="small muted">Le jumeau numérique simule 3 gNodeB et leurs terminaux chaque seconde. Idéal pour développer et présenter sans le laboratoire.</span>
        </button>
        <button className={real ? "on" : ""} onClick={() => set("real_5g")} aria-pressed={real}>
          <span className="row tight"><span className="dot" style={{ color: "var(--ok)" }} /><b>Réseau réel</b></span>
          <span className="small muted">Mesures envoyées par le collecteur depuis les VM Open5GS et UERANSIM. Les modèles restent les mêmes.</span>
        </button>
      </div>
      <Panel title="État du flux">
        <KV rows={[["Source active", real ? "Réseau réel (real_5g)" : "Démonstration (synthetic_demo)"],
          ["Dernière mesure réelle", st?.last_real_rx ? time(st.last_real_rx) : "aucune"],
          ["Terminaux simulés", st?.live_config?.n_ue ?? "—"], ["Capacité configurée", `${fmt(st?.capacity_mbps, 0)} Mbps`]]} />
      </Panel>
    </div>
  );
}

function ModelsTab() {
  const a = useAsync();
  const { data: ms, reload } = usePoll(() => api.get("/api/models/status"), 5000);
  const [evalRes, setEvalRes] = useState(null);
  const [msg, setMsg] = useState(null);
  const act = (fn, done) => a.run(async () => { const r = await fn(); setMsg(done(r)); reload(); });
  const NAMES = { handover: "Prédiction de handover", anomaly: "Détection d'anomalies", anomaly_classifier: "Type d'anomalie", demand: "Prévision de la demande" };
  return (
    <div className="stack">
      <ErrorNote error={a.error} />
      {msg && <div className="note">{msg}</div>}
      <Panel title="Modèles chargés" sub={`scikit-learn ${ms?.runtime_sklearn ?? "—"} · statut ${ms?.status ?? "—"}`} flush actions={
        <div className="row tight">
          <Button size="sm" onClick={() => act(() => api.post("/api/models/reload"), (r) => `Artefacts rechargés : ${r.status}`)}>Recharger</Button>
          <Button size="sm" variant="ghost" onClick={() => act(() => api.post("/api/models/train"), () => "Entraînement local lancé (≈ 40 s).")}>Ré-entraîner</Button>
        </div>}>
        <table className="table">
          <thead><tr><th>Modèle</th><th>Algorithme</th><th>Données</th><th>Entraîné le</th><th>Indicateurs</th><th>État</th></tr></thead>
          <tbody>{Object.entries(ms?.models || {}).map(([k, m]) => (
            <tr key={k}><td><b style={{ fontWeight: 500 }}>{NAMES[k] || k}</b><div className="xs muted">atelier {m.workshop?.replace("A", "") || "—"}</div></td>
              <td className="small">{(m.name || "—").replace(/_/g, " ")}</td>
              <td><span className={`tag ${m.data_nature === "real_5g" ? "ok" : m.data_nature === "synthetic" ? "warn" : "info"}`}>{m.data_nature === "synthetic" ? "simulées" : m.data_nature === "real_5g" ? "réelles" : m.data_nature || "—"}</span></td>
              <td className="muted small">{m.trained_at?.slice(0, 16).replace("T", " ") || "—"}</td>
              <td className="small num">{m.metrics ? ["f1", "roc_auc", "mae", "r2"].filter((x) => typeof m.metrics[x] === "number").map((x) => `${x.toUpperCase()} ${fmt(m.metrics[x], 3)}`).join(" · ") : "—"}</td>
              <td>{m.loaded ? (m.error ? <span className="tag warn" title={m.error}>Chargé</span> : <span className="tag ok">Chargé</span>) : <span className="tag crit">{m.error || "Absent"}</span>}</td></tr>
          ))}</tbody>
        </table>
      </Panel>
      <Panel title="Tester les modèles sur le réseau réel" sub="Compare les distributions simulées et réelles, puis mesure les performances si des labels existent">
        <div className="row">
          <Button variant="primary" disabled={a.busy} onClick={() => a.run(async () => setEvalRes(await api.post("/api/models/evaluate-real")))}>Évaluer sur les mesures réelles</Button>
          <Button disabled={a.busy} onClick={() => act(() => api.post("/api/models/recalibrate", { minutes: 10, target_alert_rate: 0.02 }),
            (r) => (r.error ? r.error : `Seuil recalibré : ${fmt(r.old_threshold, 3)} → ${fmt(r.new_threshold, 3)}`))}>Recalibrer le seuil d'anomalie</Button>
          <a className="btn" href={api.url("/api/datasets/export?source=real_5g")} download>Exporter les mesures réelles</a>
        </div>
        {evalRes?.error && <div className="note" style={{ marginTop: 12 }}>{evalRes.error}</div>}
        {evalRes && !evalRes.error && (
          <div className="cols-2" style={{ marginTop: 16 }}>
            {["handover", "anomaly"].map((k) => evalRes[k] && (
              <div key={k}>
                <div className="row" style={{ marginBottom: 8 }}><b>{NAMES[k]}</b><span className="muted small">{evalRes.n_real_rows} mesures</span>
                  {evalRes[k].alert_rate !== undefined && <span className="tag warn">alertes {fmt(evalRes[k].alert_rate * 100, 1)} %</span>}
                  {evalRes[k].metrics && <span className="tag ok">F1 {fmt(evalRes[k].metrics.f1, 3)}</span>}</div>
                <table className="table"><thead><tr><th>Variable</th><th className="r">KS</th><th className="r">Simulé</th><th className="r">Réel</th></tr></thead>
                  <tbody>{Object.entries(evalRes[k].drift || {}).map(([f, d]) => (
                    <tr key={f}><td className="mono">{f}</td><td className="r"><span className={`tag ${d.status === "OK" ? "ok" : d.status?.includes("FORTE") ? "crit" : "warn"}`}>{fmt(d.ks_stat, 2)}</span></td>
                      <td className="r">{fmt(d.train_median, 2)}</td><td className="r">{fmt(d.real_median, 2)}</td></tr>))}</tbody></table>
                {evalRes[k].recommendation && <div className="note" style={{ marginTop: 8 }}>{evalRes[k].recommendation}</div>}
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}

function ConnTab() {
  const { transport, snap } = useLive();
  const { data: st } = usePoll(() => api.get("/api/settings"), 5000);
  const { data: h } = usePoll(() => api.get("/api/health"), 5000);
  return (
    <div className="cols-2">
      <Panel title="Application">
        <KV rows={[["API", <span className="mono">{window.location.origin}/api</span>], ["Backend", h ? <span className="tag ok">Disponible</span> : <span className="tag crit">Injoignable</span>],
          ["Temps réel", transport === "websocket" ? <span className="tag ok">WebSocket</span> : <span className="tag warn">{transport}</span>],
          ["Cycle de calcul", snap ? `${snap.tick_ms} ms` : "—"], ["Documentation API", <a href="/docs" target="_blank" rel="noreferrer">/docs</a>]]} />
      </Panel>
      <Panel title="Intégrations">
        <KV rows={[["Blockchain", st?.blockchain_mode === "fabric" ? "Hyperledger Fabric" : "Chaîne locale"],
          ["API d'application (équipe réseau)", st?.apply_api_configured ? <span className="tag ok">Configurée</span> : <span className="tag neutral">Non configurée</span>],
          ["Ingestion protégée par jeton", st?.ingest_protected ? "Oui" : "Non"], ["Artefacts", <span className="mono xs">{st?.artifacts_dir}</span>]]} />
      </Panel>
    </div>
  );
}

function LabTab() {
  const steps = [
    ["Copier le collecteur", "Dossier collector/ sur VM1 (Open5GS, 192.168.163.129) et VM2 (UERANSIM, 192.168.163.128)."],
    ["Renseigner la configuration", "collector_config.json : adresse de 5G Nexus, interface uesimtun0, IMSI, slice, chemins des journaux."],
    ["Tester sans rien envoyer", "python3 nexus_collector.py --mode ue --dry-run --once"],
    ["Lancer la collecte", "VM2 : --mode ue · VM1 : --mode core"],
    ["Basculer la source", "Onglet Source de données → Réseau réel. Le jumeau affiche alors la topologie du laboratoire."],
  ];
  return (
    <Panel title="Brancher Open5GS / UERANSIM" style={{ maxWidth: 880 }}>
      <ol style={{ margin: 0, paddingLeft: 18, display: "flex", flexDirection: "column", gap: 12 }}>
        {steps.map(([t, d]) => <li key={t}><b style={{ fontWeight: 600 }}>{t}</b><div className="small muted">{d.includes("--") ? <code className="mono">{d}</code> : d}</div></li>)}
      </ol>
    </Panel>
  );
}
