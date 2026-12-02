import { useMemo, useState } from "react";
import { api, qs } from "../lib/api";
import { useAsync, usePoll } from "../lib/live";
import { useRouter } from "../lib/router";
import { Icon } from "../components/Icon";
import { Empty, ErrorNote, KV, Panel, RiskTag, Segmented, Stats } from "../components/ui";
import { BarChart } from "../components/charts";
import { fmt, time } from "../lib/format";

const STATUS = [{ value: "New", label: "Nouvelle" }, { value: "Investigating", label: "En analyse" }, { value: "Resolved", label: "Résolue" }];
const STATUS_LABEL = Object.fromEntries(STATUS.map((s) => [s.value, s.label]));
const METRIC_LABEL = { latency_ms: "Latence (ms)", jitter_ms: "Gigue (ms)", packet_loss_pct: "Pertes (%)", throughput_mbps: "Débit (Mbps)",
  cpu_pct: "CPU cœur (%)", mem_pct: "Mémoire (%)", latency_ratio: "Latence / objectif", throughput_ratio: "Débit / demande" };

export default function Anomalies() {
  const { query, navigate } = useRouter();
  const [risk, setRisk] = useState("");
  const [status, setStatus] = useState("open");
  const [sel, setSel] = useState(null);
  const a = useAsync();
  const ueFilter = query.get("ue") || "";
  const { data: alerts, error, reload } = usePoll(() => api.get("/api/anomalies/alerts" + qs({ risk, limit: 400 })), 3000, [risk]);
  const { data: sum } = usePoll(() => api.get("/api/anomalies/summary"), 4000);

  const list = useMemo(() => (alerts || [])
    .filter((x) => (status === "open" ? x.status !== "Resolved" : status === "all" ? true : x.status === status))
    .filter((x) => !ueFilter || x.ue_id === ueFilter)
    .sort((p, q) => (p.risk === q.risk ? q.id - p.id : p.risk === "critical" ? -1 : 1)), [alerts, status, ueFilter]);
  const s = list.find((x) => x.id === sel) || list[0];
  const n = (k, v) => (sum?.[k] || []).find((r) => Object.values(r)[0] === v)?.n || 0;
  const open = (alerts || []).filter((x) => x.status !== "Resolved");
  const timeline = (sum?.timeline || []).slice(-40).map((t) => ({ label: t.minute.slice(11), critical: t.critical || 0, warning: t.n - (t.critical || 0) }));
  const setSt = (id, st) => a.run(async () => { await api.patch(`/api/anomalies/alerts/${id}`, { status: st }); reload(); });

  return (
    <div className="stack">
      <ErrorNote error={error || a.error} />
      <Stats items={[
        { label: "Critiques non résolues", value: open.filter((x) => x.risk === "critical").length, tone: open.some((x) => x.risk === "critical") ? "crit" : "" },
        { label: "Avertissements non résolus", value: open.filter((x) => x.risk !== "critical").length },
        { label: "En analyse", value: open.filter((x) => x.status === "Investigating").length },
        { label: "Total détecté", value: fmt(n("by_risk", "critical") + n("by_risk", "warning"), 0), foot: "Isolation Forest + lissage 2 mesures sur 3" },
      ]} />

      <Panel title="Chronologie" sub="Alertes par minute" actions={
        <a className="btn sm" href={api.url("/api/anomalies/report")} target="_blank" rel="noreferrer"><Icon name="download" size={15} />Rapport</a>}>
        {timeline.length ? (
          <BarChart data={timeline} x="label" stacked height={150}
            series={[{ key: "critical", label: "Critiques", color: "#D23B3B" }, { key: "warning", label: "Avertissements", color: "#E8A243" }]} />
        ) : <Empty>Aucune alerte enregistrée pour l'instant.</Empty>}
      </Panel>

      <div className="split">
        <Panel title="Alertes" sub={ueFilter ? `Filtrées sur ${ueFilter}` : "Critiques d'abord, puis les plus récentes"} flush actions={
          <div className="row tight">
            {ueFilter && <button className="btn sm ghost" onClick={() => navigate("/anomalies")}>Tout afficher</button>}
            <Segmented size="sm" value={risk} onChange={setRisk} options={[{ value: "", label: "Toutes" }, { value: "critical", label: "Critiques" }, { value: "warning", label: "Avert." }]} />
            <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Statut" style={{ height: 28 }}>
              <option value="open">Non résolues</option><option value="all">Toutes</option>
              {STATUS.map((x) => <option key={x.value} value={x.value}>{x.label}</option>)}
            </select>
          </div>}>
          <div className="scroll" style={{ maxHeight: 560 }}>
            {!list.length && <Empty title="Rien à surveiller">Aucune alerte ne correspond à ces filtres.</Empty>}
            {list.slice(0, 200).map((x) => (
              <div key={x.id} className={`alert-row ${s?.id === x.id ? "sel" : ""}`} onClick={() => setSel(x.id)}>
                <span className="bar" style={{ background: x.risk === "critical" ? "var(--crit)" : "var(--warn)" }} />
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontWeight: 500 }}>{x.predicted_type === "atypical" ? "Comportement atypique" : x.predicted_type}<span className="muted" style={{ fontWeight: 400 }}> · {x.ue_id}</span></div>
                  <div className="xs muted">{x.slice_type} · {x.gnb_id} · {time(x.ts)}</div>
                </div>
                <div className="row tight"><RiskTag risk={x.risk} />{x.status !== "New" && <span className="tag neutral">{STATUS_LABEL[x.status]}</span>}</div>
              </div>
            ))}
          </div>
        </Panel>

        <Panel title={s ? `Alerte #${s.id}` : "Détail"} sub={s ? `${s.ue_id} · ${s.slice_type} · ${time(s.ts)}` : ""}>
          {!s ? <Empty>Sélectionnez une alerte.</Empty> : (
            <div className="stack" style={{ gap: 16 }}>
              <div className="row"><RiskTag risk={s.risk} /><span className="tag neutral">{s.predicted_type}</span></div>
              <div>
                <div className="row between small"><span className="muted">Score d'anomalie</span><b className="num">{fmt(s.score, 3)}</b></div>
                <div style={{ position: "relative", height: 8, background: "var(--surface-2)", borderRadius: 99, marginTop: 6 }}>
                  <div style={{ position: "absolute", left: 0, top: 0, bottom: 0, width: `${Math.min(100, Math.max(4, 50 + (s.score - s.threshold) * 250))}%`, background: s.risk === "critical" ? "var(--crit)" : "var(--warn)", borderRadius: 99 }} />
                  <div style={{ position: "absolute", left: "50%", top: -3, bottom: -3, width: 2, background: "var(--ink)" }} title="seuil" />
                </div>
                <div className="xs muted" style={{ marginTop: 4 }}>Trait noir : seuil de détection ({fmt(s.threshold, 3)})</div>
              </div>
              <KV rows={Object.entries(s.metrics || {}).map(([k, v]) => [METRIC_LABEL[k] || k, fmt(v, 2)])} />
              <div>
                <div className="xs muted" style={{ marginBottom: 6 }}>Statut</div>
                <Segmented size="sm" value={s.status} onChange={(v) => setSt(s.id, v)} options={STATUS} />
              </div>
              <div className="row tight">
                <button className="btn sm" onClick={() => navigate(`/twin?select=${encodeURIComponent(s.ue_id)}`)}><Icon name="twin" size={15} />Voir dans le jumeau</button>
                {s.ledger_event_id && <button className="btn sm ghost" onClick={() => navigate(`/blockchain?event=${s.ledger_event_id}`)}><Icon name="blockchain" size={15} />Preuve</button>}
              </div>
              <div className="note">Comportement atypique détecté par le modèle : à confirmer avant de conclure à une attaque.</div>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
