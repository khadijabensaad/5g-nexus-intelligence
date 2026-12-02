import { useEffect, useRef, useState } from "react";
import { api, qs } from "../lib/api";
import { useLive } from "../lib/live";
import { Icon } from "../components/Icon";
import { Empty, ErrorNote, More, Panel, Segmented, Stats } from "../components/ui";
import { LineChart } from "../components/charts";
import { fmt } from "../lib/format";

const SOURCES = [
  { value: "synthetic_demo", label: "Démonstration", title: "Dataset simulé (synthetic_demo)" },
  { value: "real_5g", label: "Réseau réel", title: "Mesures du collecteur Open5GS / UERANSIM" },
  { value: "kaggle_public", label: "Kaggle", title: "Dataset public converti au schéma commun" },
  { value: "generated_ai", label: "Généré", title: "Dernier jeu produit par l'IA générative" },
];
const COLS = [["timestamp", "Horodatage"], ["ue_id", "UE"], ["gnb_id", "gNB"], ["slice_type", "Slice"], ["latency_ms", "Latence (ms)"],
  ["jitter_ms", "Gigue (ms)"], ["throughput_mbps", "Débit (Mbps)"], ["packet_loss_pct", "Pertes (%)"], ["rsrp_dbm", "RSRP (dBm)"], ["handover_event", "HO"]];
const PAGE = 20;

export default function DataExplorer() {
  const { snap } = useLive();
  const [source, setSource] = useState(snap?.mode === "real" ? "real_5g" : "synthetic_demo");
  const [f, setF] = useState({ ue_id: "", slice_type: "", start: "", end: "" });
  const [page, setPage] = useState(1);
  const [q, setQ] = useState(null);
  const [rec, setRec] = useState(null);
  const [ts, setTs] = useState([]);
  const [err, setErr] = useState(null);

  // chaque requête porte un numéro : une réponse lente et périmée n'écrase jamais un filtre plus récent
  const seq = useRef({ q: 0, r: 0, t: 0 });
  const latest = (k, fn) => { const id = ++seq.current[k]; return (v) => { if (id === seq.current[k]) fn(v); }; };
  useEffect(() => { setErr(null); setQ(null); api.get("/api/datasets/quality" + qs({ source })).then(latest("q", setQ)).catch((e) => setErr(e.message)); }, [source]); // eslint-disable-line
  useEffect(() => { api.get("/api/datasets/records" + qs({ source, page, page_size: PAGE, ...f })).then(latest("r", setRec)).catch((e) => setErr(e.message)); }, [source, page, f]); // eslint-disable-line
  useEffect(() => {
    api.get("/api/datasets/timeseries" + qs({ source, freq: source === "real_5g" ? "30s" : "1min", ue_id: f.ue_id, slice_type: f.slice_type }))
      .then(latest("t", (d) => setTs(d.map((x) => ({ ...x, label: x.t.slice(11, 16) }))))).catch(() => setTs([]));
  }, [source, f.ue_id, f.slice_type]); // eslint-disable-line

  const upd = (k) => (e) => { setPage(1); setF({ ...f, [k]: e.target.value }); };
  const pages = rec ? Math.max(1, Math.ceil(rec.total / PAGE)) : 1;
  const exportUrl = api.url("/api/datasets/export" + qs({ source, ue_id: f.ue_id, slice_type: f.slice_type }));
  const empty = q && !q.n_rows;

  return (
    <div className="stack">
      <div className="filters">
        <Segmented value={source} options={SOURCES} onChange={(v) => { setSource(v); setPage(1); }} />
        <select value={f.slice_type} style={{ width: 150 }} onChange={upd("slice_type")} aria-label="Slice">
          <option value="">Toutes les slices</option><option>eMBB</option><option>URLLC</option><option>mMTC</option>
        </select>
        <select value={f.ue_id} onChange={upd("ue_id")} aria-label="Terminal" style={{ width: 170 }}>
          <option value="">Tous les terminaux</option>
          {(rec?.ue_ids || []).map((u) => <option key={u}>{u}</option>)}
        </select>
        <input type="datetime-local" value={f.start} onChange={upd("start")} aria-label="Début (UTC)" title="Début (UTC)" style={{ width: 190 }} />
        <input type="datetime-local" value={f.end} onChange={upd("end")} aria-label="Fin (UTC)" title="Fin (UTC)" style={{ width: 190 }} />
        <div className="spacer" />
        <a className="btn" href={exportUrl} download><Icon name="download" size={16} />Exporter CSV</a>
      </div>
      <ErrorNote error={err} />

      {empty ? (
        <Panel><Empty title="Aucune donnée pour cette source">
          {source === "real_5g" ? "Lancez le collecteur sur les VM Open5GS et UERANSIM, puis passez en mode Réseau réel." :
            source === "kaggle_public" ? "Déposez un CSV converti par le notebook A14 dans data/processed/." : "Générez d'abord un jeu dans IA générative."}
        </Empty></Panel>
      ) : (
        <>
          <Stats items={[
            { label: "Enregistrements", value: fmt(q?.n_rows, 0) },
            { label: "Terminaux", value: fmt(q?.n_ue, 0), foot: `${fmt(q?.n_gnb, 0)} gNodeB` },
            { label: "Valeurs manquantes", value: fmt(q?.missing_pct_total, 2), unit: "%", foot: `${fmt(q?.duplicates, 0)} doublons` },
            { label: "Période", value: <span style={{ fontSize: 16 }}>{q?.period ? `${q.period.start.slice(5, 16)} → ${q.period.end.slice(11, 16)}` : "—"}</span>, foot: "UTC" },
          ]} />
          <div className="cols-2">
            <Panel title="Latence" sub="Moyenne par intervalle, en ms">
              {ts.length ? <LineChart data={ts} x="label" unit="ms" area series={[{ key: "latency_ms", label: "Latence", color: "#2456D8" }, { key: "jitter_ms", label: "Gigue", color: "#0B9BB0", dash: true }]} height={200} /> : <Empty>Aucune série.</Empty>}
            </Panel>
            <Panel title="Débit par terminal" sub="Moyenne par intervalle, en Mbps">
              {ts.length ? <LineChart data={ts} x="label" unit="Mbps" area series={[{ key: "throughput_mbps", label: "Débit", color: "#7357E8" }]} height={200} /> : <Empty>Aucune série.</Empty>}
            </Panel>
          </div>
          <Panel title="Mesures" sub={`${fmt(rec?.total, 0)} lignes filtrées`} flush actions={
            <div className="pager">
              <button className="btn sm icon ghost" aria-label="Page précédente" disabled={page <= 1} onClick={() => setPage(page - 1)}>‹</button>
              <span className="num">{page} / {pages}</span>
              <button className="btn sm icon ghost" aria-label="Page suivante" disabled={page >= pages} onClick={() => setPage(page + 1)}>›</button>
            </div>}>
            <div className="scroll" style={{ maxHeight: 520 }}>
              <table className="table">
                <thead><tr>{COLS.map(([k, l]) => <th key={k} className={["latency_ms", "jitter_ms", "throughput_mbps", "packet_loss_pct", "rsrp_dbm"].includes(k) ? "r" : ""}>{l}</th>)}</tr></thead>
                <tbody>
                  {(rec?.rows || []).map((r, i) => (
                    <tr key={i}>{COLS.map(([k]) => {
                      const v = r[k];
                      if (k === "timestamp") return <td key={k} className="muted">{String(v).slice(5, 19).replace("T", " ")}</td>;
                      if (k === "slice_type") return <td key={k}><span className={`slice-dot-${v}`}>●</span> {v}</td>;
                      if (k === "handover_event") return <td key={k}>{v ? <span className="tag info">oui</span> : ""}</td>;
                      return <td key={k} className={typeof v === "number" ? "r" : ""}>{typeof v === "number" ? fmt(v, 2) : v ?? "—"}</td>;
                    })}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
          <More label="Qualité des données par colonne">
            <Panel flush>
              <table className="table">
                <thead><tr><th>Colonne</th><th className="r">Manquants</th><th className="r">Hors bornes</th><th className="r">Moyenne</th></tr></thead>
                <tbody>{Object.entries(q?.columns || {}).map(([c, v]) => (
                  <tr key={c}><td className="mono">{c}</td>
                    <td className="r">{v.missing_pct > 20 ? <span className="tag warn">{v.missing_pct} %</span> : `${v.missing_pct} %`}</td>
                    <td className="r">{v.out_of_range ? <span className="tag crit">{v.out_of_range}</span> : v.out_of_range ?? "—"}</td>
                    <td className="r">{fmt(v.mean, 2)}</td></tr>
                ))}</tbody>
              </table>
            </Panel>
          </More>
        </>
      )}
    </div>
  );
}
