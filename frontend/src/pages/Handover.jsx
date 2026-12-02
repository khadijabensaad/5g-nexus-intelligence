import { useEffect, useState } from "react";
import { api, qs } from "../lib/api";
import { usePoll } from "../lib/live";
import { useRouter } from "../lib/router";
import { Icon } from "../components/Icon";
import { Empty, ErrorNote, Meter, More, Panel, Stats } from "../components/ui";
import { LineChart, Ring } from "../components/charts";
import { SLICE_COLOR, fmt, gnbName, pct, time } from "../lib/format";

function Confusion({ cm, title }) {
  if (!cm) return null;
  const [[tn, fp], [fn, tp]] = cm;
  const cell = (v, l, c) => <div style={{ padding: "10px 12px", borderRadius: 8, background: c, textAlign: "center" }}><b className="num">{v}</b><div className="xs muted">{l}</div></div>;
  return (
    <div>
      <div className="small muted" style={{ marginBottom: 8 }}>{title}</div>
      <div style={{ display: "grid", gridTemplateColumns: "70px 1fr 1fr", gap: 6, fontSize: 12, alignItems: "center" }}>
        <span /><span className="xs muted" style={{ textAlign: "center" }}>Prédit : non</span><span className="xs muted" style={{ textAlign: "center" }}>Prédit : oui</span>
        <span className="xs muted">Réel : non</span>{cell(tn, "vrais négatifs", "#F6F7F9")}{cell(fp, "fausses alertes", "#FDF2E3")}
        <span className="xs muted">Réel : oui</span>{cell(fn, "manqués", "#FCEBEB")}{cell(tp, "détectés", "#E6F5EE")}
      </div>
    </div>
  );
}

export default function Handover() {
  const { query, navigate } = useRouter();
  const [ue, setUe] = useState(query.get("ue") || "");
  const { data, error } = usePoll(() => api.get("/api/ai/handover/live" + qs({ ue_id: ue, history: 120 })), 2000, [ue]);
  const [meta, setMeta] = useState(null);
  useEffect(() => { api.get("/api/models/handover/metadata").then(setMeta).catch(() => {}); }, []);
  const latest = (data?.latest || []).slice().sort((a, b) => b.probability - a.probability);
  useEffect(() => { if (!ue && latest.length) setUe(latest[0].ue_id); }, [latest.length]); // eslint-disable-line
  const cur = latest.find((x) => x.ue_id === ue);
  const hist = (data?.history || []).map((h) => ({ t: time(h.ts), p: h.probability, observed: h.observed }));
  const markers = hist.map((h, i) => (h.observed ? i : -1)).filter((i) => i >= 0);
  const lc = data?.live_confusion;
  const hot = !!cur?.decision;

  return (
    <div className="stack">
      <ErrorNote error={error} />
      <div className="split-l">
        <Panel title="Terminaux" sub="Triés par probabilité de handover" flush>
          <div className="scroll" style={{ maxHeight: 640 }}>
            {!latest.length && <Empty>Les prédictions apparaissent dès que le modèle est chargé.</Empty>}
            {latest.map((x) => (
              <div key={x.ue_id} className={`alert-row ${x.ue_id === ue ? "sel" : ""}`} style={{ gridTemplateColumns: "4px 1fr 70px" }} onClick={() => setUe(x.ue_id)}>
                <span className="bar" style={{ background: x.decision ? "var(--warn)" : "transparent" }} />
                <div><div style={{ fontWeight: 500 }}>{x.ue_id}</div><div className="xs muted"><span style={{ color: SLICE_COLOR[x.slice_type] }}>●</span> {x.slice_type} · {gnbName(x.gnb_id)}</div></div>
                <div><div className="xs num" style={{ textAlign: "right", marginBottom: 4 }}>{pct(x.probability)}</div><Meter value={x.probability} color={x.decision ? "var(--warn)" : undefined} /></div>
              </div>
            ))}
          </div>
        </Panel>

        <div className="stack">
          <Panel title={cur ? cur.ue_id : "Prédiction"} sub="Le terminal va-t-il changer d'antenne dans les 5 prochaines secondes ?"
            actions={cur && <button className="btn sm" onClick={() => navigate(`/twin?select=${encodeURIComponent(cur.ue_id)}`)}><Icon name="twin" size={15} />Voir dans le jumeau</button>}>
            {!cur ? <Empty>Sélectionnez un terminal.</Empty> : (
              <div className="row" style={{ alignItems: "center", gap: 28 }}>
                <div className="ho-flow" style={{ flex: 1 }}>
                  <div className="ho-node"><div className="disc"><Icon name="device" size={24} color={SLICE_COLOR[cur.slice_type]} /></div><div className="small"><b>{cur.ue_id}</b><div className="xs muted">{fmt(cur.speed_mps)} m/s</div></div></div>
                  <div className="ho-arrow" />
                  <div className="ho-node cur"><div className="disc"><Icon name="tower" size={24} color="#2456D8" /></div><div className="small"><b>{gnbName(cur.gnb_id)}</b><div className="xs muted">{fmt(cur.rsrp_dbm)} dBm · actuel</div></div></div>
                  <div className={`ho-arrow ${hot ? "hot" : ""}`} />
                  <div className={`ho-node tgt ${hot ? "hot" : ""}`}><div className="disc"><Icon name="tower" size={24} color={hot ? "#D97C06" : "#98A2B3"} /></div><div className="small"><b>{gnbName(cur.neighbor_gnb_id)}</b><div className="xs muted">{fmt(cur.neighbor_rsrp_dbm)} dBm · cible</div></div></div>
                </div>
                <div style={{ textAlign: "center", minWidth: 170 }}>
                  <Ring value={cur.probability} size={92} color={hot ? "#D97C06" : "#2456D8"} label="Probabilité de handover" />
                  <div className="small" style={{ marginTop: 6, fontWeight: 600, color: hot ? "var(--warn)" : "var(--ink-2)" }}>
                    {hot ? "Handover attendu sous 5 s" : "Pas de handover attendu"}
                  </div>
                  <div className="xs muted">seuil de décision {pct(meta?.threshold, 0)}</div>
                </div>
              </div>
            )}
          </Panel>

          <Panel title="Prédiction et événements observés" sub="Probabilité dans le temps ; bandes orange = handover réellement observé dans les 5 s">
            {hist.length > 1 ? (
              <LineChart data={hist} x="t" yMin={0} yMax={1} markers={markers} height={210}
                refLine={meta?.threshold ? { y: meta.threshold, label: "seuil" } : null}
                series={[{ key: "p", label: "P(handover ≤ 5 s)", color: "#2456D8" }]} />
            ) : <Empty>L'historique se remplit au fil des mesures.</Empty>}
          </Panel>

          <More label="Évaluation du modèle">
            <div className="stack">
              <Stats items={[
                { label: "Précision", value: fmt(meta?.metrics?.precision, 3), hint: "Part des handovers prédits qui se produisent vraiment" },
                { label: "Rappel", value: fmt(meta?.metrics?.recall, 3), hint: "Part des handovers réels qui ont été anticipés" },
                { label: "F1", value: fmt(meta?.metrics?.f1, 3) },
                { label: "ROC-AUC", value: fmt(meta?.metrics?.roc_auc, 3), foot: `${meta?.model_name || "—"} · données ${meta?.data_nature || "—"}` },
              ]} />
              <div className="cols-2">
                <Panel><Confusion cm={meta?.metrics?.confusion_matrix} title="Test (terminaux jamais vus à l'entraînement)" /></Panel>
                <Panel>{lc && <Confusion cm={[[lc.tn, lc.fp], [lc.fn, lc.tp]]} title={`En direct · ${lc.n} prédictions vérifiées`} />}</Panel>
              </div>
              <Panel title="Modèles comparés" flush>
                <table className="table">
                  <thead><tr><th>Modèle</th><th className="r">Précision</th><th className="r">Rappel</th><th className="r">F1</th><th className="r">AUC</th></tr></thead>
                  <tbody>{Object.entries(meta?.comparison || {}).map(([k, m]) => (
                    <tr key={k}><td>{k.replaceAll("_", " ")}</td><td className="r">{fmt(m.precision, 3)}</td><td className="r">{fmt(m.recall, 3)}</td><td className="r"><b>{fmt(m.f1, 3)}</b></td><td className="r">{fmt(m.roc_auc, 3)}</td></tr>
                  ))}</tbody>
                </table>
              </Panel>
            </div>
          </More>
        </div>
      </div>
    </div>
  );
}
