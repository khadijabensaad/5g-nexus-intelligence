import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { api, qs } from "../lib/api";
import { useAsync, usePoll } from "../lib/live";
import { useRouter } from "../lib/router";
import { Learn, Tech } from "../lib/mode";
import { Button, EASE, Empty, ErrorNote, KV, More, Panel, Tabs } from "../components/ui";
import { Icon } from "../components/Icon";
import { fmt, time } from "../lib/format";
import ProofPipeline, { VERDICT } from "../chain/ProofPipeline";
import FabricMap from "../chain/FabricMap";

const TYPE_LABEL = {
  anomaly_alert: "Alerte IA", handover: "Handover", metrics_digest: "Empreinte de mesures", optimization_applied: "Optimisation",
  dataset_generated: "Données générées", quantum_run: "Calcul quantique", alert_status_change: "Statut d'alerte",
  config_change: "Configuration", security_alert: "Alerte de sécurité", mitigation_applied: "Mitigation appliquée",
  mitigation_declined: "Mitigation refusée", mitigation_rolled_back: "Retour arrière", firewall_rules_changed: "Règles modifiées",
  ue_registration: "Enregistrement UE", pdu_session: "Session PDU", slice_change: "Changement de slice",
  real_registration_success: "Enregistrement (réel)", real_pdu_session_established: "Session PDU (réelle)",
  real_handover: "Handover (réel)", real_failure: "Échec (réel)", real_security_auth_failure: "Rejet d'authentification (réel)",
};
const FILTERS = [["", "Tous"], ["security_*", "Sécurité"], ["mitigation_*", "Mitigations"], ["anomaly_alert", "Alertes IA"], ["real_*", "Réseau réel"]];
const DEMO_KINDS = [["registration", "Enregistrement d'un UE"], ["pdu_session", "Session PDU"], ["handover", "Handover"],
  ["slice_change", "Changement de slice"], ["config_change", "Modification de configuration"]];
const short = (h, n = 10) => (h ? `${h.slice(0, n)}…${h.slice(-6)}` : "—");
const label = (t) => TYPE_LABEL[t] || t;

export default function Blockchain() {
  const { query } = useRouter();
  const [tab, setTab] = useState("proof");
  const { data: st } = usePoll(() => api.get("/api/blockchain/status"), 4000);
  const { data: fab, reload: reloadFab } = usePoll(() => api.get("/api/blockchain/fabric/status"), 10000);
  return (
    <div className="stack">
      <div className="ledgers">
        <LedgerCard st={st} />
        <FabricCard fab={fab} onOpen={() => setTab("fabric")} />
      </div>
      <Tabs value={tab} onChange={setTab} tabs={[{ value: "proof", label: "Preuve" }, { value: "fabric", label: "Réseau Fabric" }, { value: "audit", label: "Audit" }]} />
      {tab === "proof" && <Proof initial={query.get("event")} />}
      {tab === "fabric" && <FabricTab fab={fab} reload={reloadFab} />}
      {tab === "audit" && <Audit />}
    </div>
  );
}

function LedgerCard({ st }) {
  const [chain, setChain] = useState(null);
  const a = useAsync();
  const ok = chain && chain.chain_ok && !chain.tampered_events.length;
  return (
    <div className="ledger-card">
      <div className="row between"><span className="row tight"><Icon name="blockchain" /><b>Registre local SHA-256</b></span><span className="tag ok">actif</span></div>
      <div className="ledger-nums">
        <div><b className="num">{fmt(st?.n_events, 0)}</b><span>événements</span></div>
        <div><b className="num">{fmt(st?.n_blocks, 0)}</b><span>blocs</span></div>
        <div>{chain ? <b style={{ color: ok ? "var(--ok)" : "var(--crit)" }}>{ok ? "Intègre" : `${chain.tampered_events.length + chain.invalid_blocks.length} anomalie(s)`}</b>
          : <Button size="sm" onClick={() => a.run(async () => setChain(await api.post("/api/blockchain/verify-chain")))} disabled={a.busy}>Vérifier la chaîne</Button>}
          <span>{chain ? `${chain.n_checked} vérifiés` : "recalcule tout"}</span></div>
      </div>
    </div>
  );
}

function FabricCard({ fab, onOpen }) {
  const state = !fab ? ["neutral", "…"] : fab.available ? ["ok", "en ligne"] : ["neutral", "indisponible"];
  return (
    <button className="ledger-card click" onClick={onOpen}>
      <div className="row between"><span className="row tight"><Icon name="link" /><b>Hyperledger Fabric 2.5</b></span><span className={`tag ${state[0]}`}>{state[1]}</span></div>
      <div className="ledger-nums">
        <div><b className="num">{fab?.channel_height ?? "—"}</b><span>blocs · {fab?.channel || "nexuschannel"}</span></div>
        <div><b className="num">{fmt(fab?.anchors?.committed, 0)}</b><span>ancrés</span></div>
        <div><b className="num" style={{ color: fab?.anchors?.pending ? "var(--warn)" : undefined }}>{fmt(fab?.anchors?.pending, 0)}</b><span>en attente</span></div>
      </div>
      {fab && !fab.anchoring && <div className="xs muted">Ancrage désactivé : NEXUS_BLOCKCHAIN_MODE=local</div>}
    </button>
  );
}

// ======================================================================= preuve
function Proof({ initial }) {
  const [type, setType] = useState("");
  const [sel, setSel] = useState(initial);
  const [detail, setDetail] = useState(null);
  const [verif, setVerif] = useState(null);
  const [progress, setProgress] = useState(0);
  const [kind, setKind] = useState("registration");
  const timer = useRef(null);
  const a = useAsync();
  const { data: evs, error, reload } = usePoll(() => api.get("/api/blockchain/events" + qs({ limit: 60, event_type: type })), 4000, [type]);
  const { data: blocks } = usePoll(() => api.get("/api/blockchain/blocks?limit=5"), 5000);

  const load = async (id) => { setVerif(null); setProgress(0); setDetail(await api.get(`/api/blockchain/events/${id}`)); };
  useEffect(() => { if (sel) a.run(() => load(sel)); }, [sel]); // eslint-disable-line
  useEffect(() => { if (!sel && evs?.length) setSel(evs[0].event_id); }, [evs]); // eslint-disable-line
  useEffect(() => () => clearInterval(timer.current), []);

  const play = (v) => {
    clearInterval(timer.current);
    setVerif(v); setProgress(0);
    let i = 0;
    timer.current = setInterval(() => { i += 1; setProgress(i); if (i >= 5) clearInterval(timer.current); }, 280);
  };
  const verify = () => a.run(async () => { const v = await api.post("/api/blockchain/verify", { event_id: sel }); setDetail(await api.get(`/api/blockchain/events/${sel}`)); play(v); });
  const tamper = () => a.run(async () => { await api.post("/api/blockchain/tamper-demo", { event_id: sel }); setDetail(await api.get(`/api/blockchain/events/${sel}`)); play(await api.post("/api/blockchain/verify", { event_id: sel })); });
  const restore = () => a.run(async () => { await api.post("/api/blockchain/restore", { event_id: sel }); setDetail(await api.get(`/api/blockchain/events/${sel}`)); play(await api.post("/api/blockchain/verify", { event_id: sel })); });
  const create = () => a.run(async () => { const r = await api.post("/api/blockchain/demo-event", { kind }); await reload(); setSel(r.event_id); });
  const finished = verif && progress >= 5;
  const tone = verif ? VERDICT[verif.verdict] : null;

  return (
    <div className="stack">
      <ErrorNote error={error || a.error} />
      <Panel title="Pipeline de preuve" sub={detail ? `${label(detail.event_type)} · ${detail.event_id}` : "Choisissez une transaction"}
        actions={<div className="row tight">
          <select value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Événement à créer">{DEMO_KINDS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
          <Button size="sm" icon="plus" onClick={create} disabled={a.busy}>Créer</Button>
        </div>}>
        <ProofPipeline detail={detail} verif={verif} progress={progress} labelOf={label} />
        <div className="proof-foot">
          <AnimatePresence mode="wait">
            {finished ? (
              <motion.div key={verif.verdict + verif.verified_at} className={`verdict ${tone}`} initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.22, ease: EASE }}>
                <Icon name={tone === "ok" ? "shieldcheck" : tone === "crit" ? "anomaly" : "clock"} size={20} />
                <div><b>{verif.verdict}</b>
                  <div className="xs">{tone === "ok" ? "Le contenu hors chaîne correspond exactement à l'empreinte scellée."
                    : tone === "crit" ? "Le contenu a été modifié après son enregistrement : l'empreinte recalculée ne correspond plus."
                      : tone === "warn" ? "Contrôle local réussi ; l'ancrage Fabric n'est pas encore validé."
                        : "Contrôle local effectué ; Fabric ne répond pas pour la contre-vérification."}</div></div>
              </motion.div>
            ) : <div className="xs muted">{detail ? "Vérifier recalcule l'empreinte et la compare au registre." : ""}</div>}
          </AnimatePresence>
          <div className="row tight">
            <Button variant="primary" icon="refresh" onClick={verify} disabled={!sel || a.busy}>Vérifier</Button>
            {detail && (!detail.tampered_demo_active
              ? <Button variant="danger" onClick={tamper} disabled={a.busy}>Simuler une falsification</Button>
              : <Button onClick={restore} disabled={a.busy}>Restaurer</Button>)}
          </div>
        </div>
        <Tech>{detail && (
          <More label="Contenu hors chaîne et contrôles">
            <div className="cols-2">
              <pre className="code" style={{ maxHeight: 240 }}>{JSON.stringify(detail.offchain_payload, null, 2)}</pre>
              <KV rows={[["Empreinte scellée", <span className="mono">{short(detail.payload_hash, 16)}</span>],
                verif && ["Recalculée", <span className="mono">{short(verif.recomputed_hash, 16)}</span>],
                verif && ["Merkle / bloc / chaînage", `${verif.block.merkle_ok ? "✓" : "✗"} / ${verif.block.hash_ok ? "✓" : "✗"} / ${verif.block.link_ok ? "✓" : "✗"}`],
                verif?.fabric?.tx_id && ["Transaction Fabric", <span className="mono">{short(verif.fabric.tx_id, 12)}</span>],
                verif?.fabric?.tx_timestamp && ["Horodatage Fabric", verif.fabric.tx_timestamp],
                verif?.fabric?.submitter && ["Soumis par", verif.fabric.submitter]]} />
            </div>
          </More>)}</Tech>
      </Panel>

      <div className="split wide-l">
        <Panel title="Transactions" flush actions={<div className="seg sm">{FILTERS.map(([v, l]) => (
          <button key={v} className={type === v ? "on" : ""} onClick={() => setType(v)}>{l}</button>))}</div>}>
          <div className="scroll" style={{ maxHeight: 420 }}>
            {!evs?.length ? <Empty>Aucune transaction de ce type.</Empty> : (
              <table className="table">
                <thead><tr><th>Bloc</th><th>Événement</th><th>Heure</th><th>Empreinte</th><th>Fabric</th></tr></thead>
                <tbody>{evs.map((e) => (
                  <tr key={e.event_id} className={`click ${sel === e.event_id ? "sel" : ""}`} onClick={() => setSel(e.event_id)}>
                    <td className="num">#{e.block_height}</td><td>{label(e.event_type)}</td>
                    <td className="muted">{time(e.ts)}</td><td className="mono">{short(e.payload_hash, 8)}</td>
                    <td>{e.fabric_status ? <span className={`tag ${e.fabric_status === "committed" ? "ok" : e.fabric_status === "pending" ? "warn" : "crit"}`}>
                      {({ committed: "ancré", pending: "en attente", error: "erreur" })[e.fabric_status]}</span> : <span className="xs muted">local</span>}</td>
                  </tr>))}</tbody>
              </table>
            )}
          </div>
        </Panel>
        <Panel title="Derniers blocs" sub="Chaque bloc contient l'empreinte du précédent">
          <div className="vchain">
            {(blocks || []).map((b, i) => (
              <motion.div key={b.height} className="vblock" initial={i === 0 ? { opacity: 0, y: -6 } : false} animate={{ opacity: 1, y: 0 }}>
                <div className="row between"><b className="num">#{b.height}</b><span className="xs muted">{b.n_events} évt · {time(b.ts)}</span></div>
                <div className="mono xs muted">{short(b.block_hash, 12)}</div>
                <Tech><div className="mono xs" style={{ color: "var(--faint)" }}>préc. {short(b.prev_hash, 8)}</div></Tech>
              </motion.div>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
}

// ======================================================================= Fabric
function FabricTab({ fab, reload }) {
  const [flow, setFlow] = useState(null);
  const [proof, setProof] = useState(null);
  const { data: proofs, reload: reloadProofs } = usePoll(() => api.get("/api/blockchain/fabric/proofs"), 0);
  const a = useAsync();
  const run = () => a.run(async () => {
    setProof(null);
    const seq = ["endorse", "order", "commit", "query"];
    let i = 0;
    setFlow(seq[0]);
    const t = setInterval(() => { i = (i + 1) % seq.length; setFlow(seq[i]); }, 1100);
    try { setProof(await api.post("/api/blockchain/fabric/proof")); } finally { clearInterval(t); setFlow(null); reload(); reloadProofs(); }
  });
  const last = proof || proofs?.[0];
  return (
    <div className="split wide-l">
      <Panel title="Réseau déployé" sub={fab?.available ? `Politique d'endossement : ${fab.policy}` : (fab?.reason || "")}
        actions={<Button size="sm" variant="primary" icon="play" onClick={run} disabled={a.busy}>{a.busy ? "Transaction en cours…" : "Tester une transaction"}</Button>}>
        <FabricMap status={fab} flow={flow} />
        <div className="legend-row">
          <span><i style={{ background: "#12925A" }} />en marche</span><span><i style={{ background: "#D23B3B" }} />arrêté</span>
          <span><i className="dash" />non démarré ou non vérifiable</span>
        </div>
        <Learn><p className="small muted" style={{ marginBottom: 0 }}>Une transaction est exécutée et signée par les deux organisations, ordonnée dans un bloc par l'orderer, puis copiée sur chaque peer.</p></Learn>
        {!fab?.available && (
          <div className="note" style={{ marginTop: 12 }}>Fabric n'est pas démarré sur cette machine. Sur la VM Ubuntu :
            <pre className="code">bash deploy/fabric/setup_fabric.sh{"\n"}bash deploy/fabric/fabric_proof.sh</pre></div>
        )}
      </Panel>
      <div className="stack">
        <Panel title="Dernier test" sub={last ? time(last.ts) : "aucun test enregistré"}>
          {!last ? <Empty>Le test envoie une transaction puis la relit depuis Org1 et Org2.</Empty> : (
            <div className="stack" style={{ gap: 6 }}>
              <div className={`tag ${last.ok ? "ok" : "crit"}`} style={{ alignSelf: "flex-start" }}>{last.ok ? "Transaction validée et relue" : "Échec"}</div>
              {last.steps.map((s, i) => (
                <div key={i} className="proof-step"><Icon name={s.ok ? "check" : "x"} size={14} color={s.ok ? "#12925A" : "#D23B3B"} />
                  <div><div className="small">{s.step}{s.ms != null && <span className="muted"> · {s.ms} ms</span>}</div>
                    <Tech><div className="mono xs muted" style={{ wordBreak: "break-all" }}>{String(s.out).slice(0, 160)}</div></Tech></div></div>
              ))}
            </div>
          )}
        </Panel>
        <Panel title="Local ou Fabric ?">
          <table className="table cmp">
            <thead><tr><th /><th>Registre local</th><th>Fabric</th></tr></thead>
            <tbody>
              <tr><td className="muted">Copies</td><td>1 (le backend)</td><td>1 par peer (Org1, Org2)</td></tr>
              <tr><td className="muted">Validation</td><td>le backend seul</td><td>2 organisations + orderer</td></tr>
              <tr><td className="muted">Falsifier exige</td><td>l'accès au serveur</td><td>l'accord des 2 organisations</td></tr>
              <tr><td className="muted">Temps</td><td>&lt; 1 ms</td><td>≈ 2 s par lot de 20</td></tr>
              <tr><td className="muted">Où</td><td>partout (Windows, VM)</td><td>VM Ubuntu + Docker</td></tr>
            </tbody>
          </table>
          <Learn><p className="xs muted" style={{ marginBottom: 0 }}>Le registre local montre le principe ; seul Fabric constitue un registre partagé entre organisations.</p></Learn>
        </Panel>
      </div>
    </div>
  );
}

// ======================================================================= audit
function Audit() {
  const [type, setType] = useState("");
  const { data: evs } = usePoll(() => api.get("/api/blockchain/events" + qs({ limit: 300, event_type: type })), 6000, [type]);
  const csv = () => {
    const rows = [["event_id", "type", "ts", "source", "block", "sha256", "fabric_status", "fabric_tx"],
      ...(evs || []).map((e) => [e.event_id, e.event_type, e.ts, e.source, e.block_height, e.payload_hash, e.fabric_status || "local", e.fabric_tx_id || ""])];
    const url = URL.createObjectURL(new Blob([rows.map((r) => r.join(",")).join("\n")], { type: "text/csv" }));
    Object.assign(document.createElement("a"), { href: url, download: "audit_blockchain.csv" }).click();
    URL.revokeObjectURL(url);
  };
  return (
    <Panel title="Historique d'audit" sub="Qui, quoi, quand : chaque ligne est scellée dans un bloc" flush
      actions={<div className="row tight">
        <div className="seg sm">{FILTERS.map(([v, l]) => <button key={v} className={type === v ? "on" : ""} onClick={() => setType(v)}>{l}</button>)}</div>
        <Button size="sm" icon="download" onClick={csv}>CSV</Button></div>}>
      <div className="scroll" style={{ maxHeight: 600 }}>
        <table className="table">
          <thead><tr><th>Horodatage</th><th>Événement</th><th>Source</th><th>Bloc</th><th>SHA-256</th><th>Transaction Fabric</th></tr></thead>
          <tbody>{(evs || []).map((e) => (
            <tr key={e.event_id}>
              <td className="num muted">{new Date(e.ts).toLocaleString("fr-FR")}</td><td>{label(e.event_type)}</td>
              <td className="small muted">{e.source}</td><td className="num">#{e.block_height}</td>
              <td className="mono">{short(e.payload_hash, 12)}</td>
              <td className="mono">{e.fabric_tx_id ? short(e.fabric_tx_id, 10) : <span className="muted">{e.fabric_status || "—"}</span>}</td>
            </tr>))}</tbody>
        </table>
      </div>
    </Panel>
  );
}
