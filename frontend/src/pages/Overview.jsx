import { useEffect, useRef, useState } from "react";
import Twin from "../twin/Twin";
import { api } from "../lib/api";
import { useLive, usePoll } from "../lib/live";
import { useRouter } from "../lib/router";
import { Hint, Meter, Panel, Stats } from "../components/ui";
import { Sparkline } from "../components/charts";
import { Icon } from "../components/Icon";
import { SLICES, SLICE_COLOR, SLICE_HINT, fmt, gnbName, time } from "../lib/format";

export function EventList({ events, limit = 14, onPick }) {
  if (!events.length) return <div className="empty"><b>Aucun événement</b>Les handovers et les alertes apparaîtront ici.</div>;
  return (
    <div>
      {events.slice(0, limit).map((e, i) => {
        const ho = e.type === "handover";
        const cls = ho ? (e.success ? "ho" : "fail") : e.risk === "critical" ? "crit" : "warn";
        return (
          <div key={`${e.ts}-${e.ue_id}-${i}`} className="event-row" onClick={() => onPick?.(e)} role="button" tabIndex={0}>
            <span className={`event-ic ${cls}`}><Icon name={ho ? "handover" : "anomaly"} size={15} /></span>
            <div style={{ minWidth: 0, flex: 1 }}>
              <div style={{ fontWeight: 500 }}>
                {ho ? (e.success ? "Handover" : "Handover échoué") : e.risk === "critical" ? "Anomalie critique" : "Anomalie"}
                <span className="muted" style={{ fontWeight: 400 }}> · {e.ue_id}</span>
              </div>
              <div className="xs muted">
                {ho ? `${gnbName(e.from)} → ${e.to ? gnbName(e.to) : "cible inconnue"}` : (e.kind || "comportement atypique")}
              </div>
            </div>
            <span className="xs muted num">{time(e.ts)}</span>
          </div>
        );
      })}
    </div>
  );
}

export default function Overview() {
  const { snap, events } = useLive();
  const { navigate } = useRouter();
  const { data: o } = usePoll(() => api.get("/api/network/overview"), 2000);
  const hist = useRef({ eMBB: [], URLLC: [], mMTC: [] });
  const [, force] = useState(0);
  useEffect(() => {
    if (!o?.slices) return;
    SLICES.forEach((s) => { const v = o.slices[s]?.latency_ms; if (v != null) hist.current[s] = [...hist.current[s], v].slice(-40); });
    force((x) => x + 1);
  }, [o]);

  const k = snap?.kpis || {};
  return (
    <div className="stack">
      <Stats items={[
        { label: "Terminaux actifs", value: fmt(k.active_ue, 0), foot: `${snap?.gnbs?.length ?? "—"} gNodeB · ${snap?.mode === "real" ? "réseau réel" : "démonstration"}` },
        { label: "Latence moyenne", value: fmt(k.latency_ms), unit: "ms", foot: "Tous terminaux, dernière mesure" },
        { label: "Débit total", value: fmt(k.throughput_mbps, 0), unit: "Mbps", foot: `Capacité ${fmt((snap?.gnbs || []).reduce((a, g) => a + (g.capacity_mbps || 0), 0), 0)} Mbps` },
        { label: "Alertes critiques", value: fmt(o?.critical_alerts, 0), tone: o?.critical_alerts ? "crit" : "", foot: o?.open_alerts === 1 ? "1 alerte non résolue" : `${fmt(o?.open_alerts, 0)} alertes non résolues` },
      ]} />

      <div className="overview-main">
        <Twin compact />
        <Panel title="Événements récents" sub="Handovers et anomalies en direct" flush style={{ display: "flex", flexDirection: "column", overflow: "hidden" }}>
          <div style={{ overflowY: "auto", maxHeight: 470 }}>
            <EventList events={events} onPick={(e) => navigate(e.type === "alert" ? `/anomalies?ue=${e.ue_id}` : `/twin?select=${e.ue_id}`)} />
          </div>
        </Panel>
      </div>

      <Panel title="Performance des slices" sub="Latence moyenne sur la dernière minute, comparée à l'objectif de la slice" flush>
        {SLICES.map((s) => {
          const d = o?.slices?.[s];
          const ok = d?.sla_ok_pct;
          return (
            <div key={s} className="slice-row">
              <div className="name"><span className="dot" style={{ color: SLICE_COLOR[s] }} />{s}<Hint text={SLICE_HINT[s]} /></div>
              <div><div className="k">Latence</div><b>{fmt(d?.latency_ms)} ms</b> <span className="xs muted">/ {d?.target_latency_ms ?? "—"} ms</span></div>
              <div><div className="k">Débit</div><b>{fmt(d?.throughput_mbps)} Mbps</b> <span className="xs muted">· {d?.n_ue ?? 0} UE</span></div>
              <div>
                <div className="k">Objectif respecté</div>
                <div className="row" style={{ gap: 10 }}><b style={{ width: 44 }}>{fmt(ok, 0)} %</b>
                  <div style={{ flex: 1 }}><Meter value={ok || 0} max={100} color={ok < 80 ? "var(--warn)" : SLICE_COLOR[s]} /></div></div>
              </div>
              <div className="spark"><Sparkline values={hist.current[s]} color={SLICE_COLOR[s]} /></div>
            </div>
          );
        })}
      </Panel>
    </div>
  );
}
