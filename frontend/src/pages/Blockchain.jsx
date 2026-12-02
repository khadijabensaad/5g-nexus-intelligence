import { useEffect, useState } from "react";
import { api, qs } from "../lib/api";
import { useAsync, usePoll } from "../lib/live";
import { useRouter } from "../lib/router";
import { Button, Empty, ErrorNote, KV, More, Panel, Stats } from "../components/ui";
import { fmt, time } from "../lib/format";

const TYPES = [["", "Tous les types"], ["anomaly_alert", "Alertes"], ["handover", "Handovers"], ["metrics_digest", "Empreintes de mesures"],
  ["optimization_applied", "Optimisations"], ["dataset_generated", "Données générées"], ["quantum_run", "Calculs quantiques"],
  ["alert_status_change", "Statuts d'alerte"], ["config_change", "Configuration"], ["real_handover", "Handovers réels"]];
const TYPE_LABEL = Object.fromEntries(TYPES);
const short = (h, n = 10) => (h ? `${h.slice(0, n)}…${h.slice(-6)}` : "—");

export default function Blockchain() {
  const { query } = useRouter();
  const [type, setType] = useState("");
  const [sel, setSel] = useState(query.get("event"));
  const [detail, setDetail] = useState(null);
  const [verif, setVerif] = useState(null);
  const [chain, setChain] = useState(null);
  const a = useAsync();
  const { data: st } = usePoll(() => api.get("/api/blockchain/status"), 4000);
  const { data: evs, error } = usePoll(() => api.get("/api/blockchain/events" + qs({ limit: 80, event_type: type })), 4000, [type]);
  const { data: blocks } = usePoll(() => api.get("/api/blockchain/blocks?limit=6"), 5000);

  const load = async (id) => { setVerif(null); setDetail(await api.get(`/api/blockchain/events/${id}`)); };
  useEffect(() => { if (sel) a.run(() => load(sel)); }, [sel]); // eslint-disable-line
  const verify = () => a.run(async () => { setVerif(await api.post("/api/blockchain/verify", { event_id: sel })); setDetail(await api.get(`/api/blockchain/events/${sel}`)); });
  const tamper = () => a.run(async () => { await api.post("/api/blockchain/tamper-demo", { event_id: sel }); setVerif(await api.post("/api/blockchain/verify", { event_id: sel })); setDetail(await api.get(`/api/blockchain/events/${sel}`)); });
  const restore = () => a.run(async () => { await api.post("/api/blockchain/restore", { event_id: sel }); setVerif(await api.post("/api/blockchain/verify", { event_id: sel })); setDetail(await api.get(`/api/blockchain/events/${sel}`)); });
  const ok = verif && verif.integrity_ok && verif.block_ok;

  return (
    <div className="stack">
      <ErrorNote error={error || a.error} />
      <Stats items={[
        { label: "Événements enregistrés", value: fmt(st?.n_events, 0) },
        { label: "Blocs", value: fmt(st?.n_blocks, 0), foot: st?.last_block ? `dernier à ${time(st.last_block.ts)}` : "" },
        { label: "Registre", value: <span style={{ fontSize: 18 }}>{st?.mode === "fabric" ? "Hyperledger Fabric" : "Chaîne SHA-256 locale"}</span>,
          foot: st?.mode === "fabric" ? `${st.fabric_channel} / ${st.fabric_chaincode}` : "NEXUS_BLOCKCHAIN_MODE=fabric pour Fabric" },
        { label: "Intégrité globale", value: chain ? <span style={{ fontSize: 18, color: chain.chain_ok && !chain.tampered_events.length ? "var(--ok)" : "var(--crit)" }}>
          {chain.chain_ok && !chain.tampered_events.length ? "Intacte" : `${chain.tampered_events.length} falsifié(s)`}</span> : <Button size="sm" onClick={() => a.run(async () => setChain(await api.post("/api/blockchain/verify-chain")))}>Vérifier la chaîne</Button>,
          foot: chain ? `${chain.n_checked} événements vérifiés` : "Recalcule tous les hash" },
      ]} />

      <Panel title="Derniers blocs" sub="Chaque bloc référence le hash du précédent">
        <div className="chainviz">
          {(blocks || []).slice().reverse().map((b, i) => (
            <div key={b.height} style={{ display: "contents" }}>
              {i > 0 && <div className="link" style={{ flex: "0 0 22px", height: 1, background: "var(--line-strong)" }} />}
              <div className="block">
                <div className="row between"><b className="num">#{b.height}</b><span className="xs muted">{b.n_events} évt.</span></div>
                <div className="mono xs muted" style={{ marginTop: 4 }}>{short(b.block_hash, 8)}</div>
                <div className="xs muted">{time(b.ts)}</div>
              </div>
            </div>
          ))}
        </div>
      </Panel>

      <div className="split">
        <Panel title="Transactions" flush actions={
          <select value={type} onChange={(e) => setType(e.target.value)} aria-label="Type">{TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>}>
          <div className="scroll" style={{ maxHeight: 520 }}>
            <table className="table">
              <thead><tr><th>Bloc</th><th>Type</th><th>Heure</th><th>Empreinte SHA-256</th></tr></thead>
              <tbody>{(evs || []).map((e) => (
                <tr key={e.event_id} className={`click ${sel === e.event_id ? "sel" : ""}`} onClick={() => setSel(e.event_id)}>
                  <td className="num">#{e.block_height}</td><td>{TYPE_LABEL[e.event_type] || e.event_type}</td>
                  <td className="muted">{time(e.ts)}</td><td className="mono">{short(e.payload_hash)}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        </Panel>

        <Panel title="Vérification" sub={detail ? detail.event_id : "Sélectionnez une transaction"}>
          {!detail ? <Empty>Le contenu reste hors chaîne ; seule son empreinte est enregistrée dans le bloc.</Empty> : (
            <div className="stack" style={{ gap: 16 }}>
              <KV rows={[["Type", TYPE_LABEL[detail.event_type] || detail.event_type], ["Source", detail.source], ["Bloc", `#${detail.block?.height}`],
                ["Empreinte enregistrée", <span className="mono">{short(detail.payload_hash, 12)}</span>],
                detail.tx_id && ["Transaction Fabric", <span className="mono">{short(detail.tx_id, 8)}</span>]]} />
              {verif && (
                <div className={`tag ${ok ? "ok" : "crit"}`} style={{ height: "auto", padding: "10px 12px", display: "block", whiteSpace: "normal" }}>
                  <b>{ok ? "Intègre" : "Falsification détectée"}</b>
                  <div className="xs" style={{ marginTop: 4, opacity: 0.9 }}>Hash recalculé <span className="mono">{short(verif.recomputed_hash, 12)}</span></div>
                  <div className="xs" style={{ opacity: 0.9 }}>Merkle {verif.block.merkle_ok ? "✓" : "✗"} · hash du bloc {verif.block.hash_ok ? "✓" : "✗"} · chaînage {verif.block.link_ok ? "✓" : "✗"}</div>
                </div>
              )}
              <div className="row tight">
                <Button variant="primary" onClick={verify} disabled={a.busy}>Vérifier</Button>
                {!detail.tampered_demo_active ? <Button variant="danger" onClick={tamper} disabled={a.busy}>Simuler une falsification</Button>
                  : <Button onClick={restore} disabled={a.busy}>Restaurer</Button>}
              </div>
              <More label="Contenu hors chaîne">
                <pre className="mono" style={{ margin: 0, background: "var(--surface-2)", padding: 12, borderRadius: 8, maxHeight: 260, overflow: "auto", fontSize: 11.5 }}>
                  {JSON.stringify(detail.offchain_payload, null, 2)}
                </pre>
              </More>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
