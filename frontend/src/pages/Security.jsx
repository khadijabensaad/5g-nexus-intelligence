import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { api, qs } from "../lib/api";
import { useAsync, usePoll } from "../lib/live";
import { useRouter } from "../lib/router";
import { Learn, Tech, useBeginner } from "../lib/mode";
import { Button, EASE, Empty, ErrorNote, KV, Modal, More, Panel, Stats, Tabs } from "../components/ui";
import { Icon } from "../components/Icon";
import { Term } from "../components/Glossary";
import { fmt, time } from "../lib/format";
import AttackScene from "../security/AttackScene";
import BeforeAfter from "../security/BeforeAfter";

const SCEN_ICON = { dos: "bug", spoofing: "link", intrusion: "lock" };
const STATE = { calme: ["ok", "Calme"], surveillance: ["warn", "Surveillance"], incident: ["crit", "Incident"] };
const STEPS = ["Référence", "Attaque", "Détection", "Protection proposée", "Confirmation", "Après"];
const ACTION = { allow: ["ok", "Autoriser"], deny: ["crit", "Bloquer"], limit: ["warn", "Limiter"] };

export default function Security() {
  const { query } = useRouter();
  const [tab, setTab] = useState(query.get("tab") || "lab");
  const { data: dash, reload } = usePoll(() => api.get("/api/security/dashboard"), 5000);
  const st = STATE[dash?.state] || ["neutral", "—"];
  const topCats = (dash?.categories || []).filter((c) => c.n && c.key !== "normal").sort((a, b) => b.n - a.n).slice(0, 2);
  return (
    <div className="stack">
      <Stats items={[
        { label: "État de sécurité", value: <span className={`state-pill ${st[0]}`}><span className="dot" />{st[1]}</span>,
          foot: `${dash?.window_min ?? 15} dernières minutes` },
        { label: "Alertes IA", value: fmt(dash?.ai_alerts, 0), foot: topCats.length ? topCats.map((c) => `${c.label} ${c.n}`).join(" · ") : "aucune catégorie dominante" },
        { label: "Événements de sécurité", value: fmt(dash?.security_events, 0),
          foot: dash?.real_auth_failures ? `${dash.real_auth_failures} rejets d'authentification réels` : "journaux AMF, UPF, firewall" },
        { label: "Règles actives", value: <span>v{dash?.ruleset?.version ?? "—"}</span>,
          foot: dash ? `${dash.ruleset.n_firewall} règles · anti-usurpation ${dash.ruleset.anti_spoofing ? "activé" : "désactivé"}` : "" },
      ]} />
      <Tabs value={tab} onChange={setTab} tabs={[{ value: "lab", label: "Laboratoire" }, { value: "rules", label: "Protection" },
        { value: "journal", label: "Journal" }]} />
      {tab === "lab" && <Lab onDone={reload} goRules={() => setTab("rules")} />}
      {tab === "rules" && <Protection onChange={reload} />}
      {tab === "journal" && <Journal />}
    </div>
  );
}

// ======================================================================= laboratoire
function Lab({ onDone, goRules }) {
  const beginner = useBeginner();
  const { navigate } = useRouter();
  const { data: scenarios } = usePoll(() => api.get("/api/security/scenarios"), 0);
  const [scenario, setScenario] = useState("dos");
  const [run, setRun] = useState(null);
  const [after, setAfter] = useState(null);
  const [idx, setIdx] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [accept, setAccept] = useState([]);
  const [confirm, setConfirm] = useState(false);
  const [fromBase, setFromBase] = useState(true);
  const a = useAsync();

  const series = useMemo(() => (run ? [...run.series, ...(after?.series || [])] : []), [run, after]);
  const attackEnd = run ? run.series.length - 1 : 0;
  const cur = series[Math.min(idx, series.length - 1)];
  const phase = cur?.phase || "baseline";
  const detT = run?.detection?.detected ? run.detection.detection_t : null;
  const detected = detT != null && cur && cur.t >= detT;
  const protectedNow = !!(after && phase === "mitigated" && after.applied?.length);
  const awaiting = run && !after && idx >= attackEnd;
  const done = after && idx >= series.length - 1;
  const step = !run ? -1 : phase === "baseline" ? 0 : phase === "attack" && !detected ? 1 : phase === "attack" && !awaiting ? 2
    : awaiting ? (confirm ? 4 : 3) : 5;
  const info = (scenarios || []).find((s) => s.id === scenario);
  const logs = useMemo(() => {
    if (!run || !cur) return [];
    return [...run.logs, ...(after?.logs || [])].filter((l) => l.t <= cur.t).slice(-4).reverse();
  }, [run, after, cur]);

  useEffect(() => {
    if (!playing || !series.length) return undefined;
    if (idx >= series.length - 1 || (!after && idx >= attackEnd)) { setPlaying(false); return undefined; }
    const t = setTimeout(() => setIdx((i) => i + 1), 95);
    return () => clearTimeout(t);
  }, [playing, idx, series.length, after, attackEnd]);
  useEffect(() => { if (awaiting) setAccept((run.proposals || []).map((_, i) => i)); }, [awaiting]); // eslint-disable-line
  useEffect(() => { if (done) onDone?.(); }, [done]); // eslint-disable-line

  const start = () => a.run(async () => {
    setAfter(null); setIdx(0); setRun(null); setConfirm(false);
    const r = await api.post("/api/security/runs", { scenario, from_base: fromBase });
    setRun(r); setPlaying(true);
  });
  const mitigate = (list) => a.run(async () => {
    setConfirm(false);
    const m = await api.post(`/api/security/runs/${run.run_id}/mitigate`, { accept: list, operator: "opérateur (interface)" });
    setAfter(m); setIdx(run.series.length); setPlaying(true);
  });
  const rollback = () => a.run(async () => {
    await api.post("/api/security/rollback", { version: after.previous_version });
    setAfter({ ...after, rolledBack: true }); onDone?.();
  });

  return (
    <div className="stack">
      <ErrorNote error={a.error} />
      <div className="lab">
        <div className="lab-scenarios" role="radiogroup" aria-label="Scénario">
          {(scenarios || []).map((s) => (
            <button key={s.id} role="radio" aria-checked={scenario === s.id} className={`scen ${scenario === s.id ? "on" : ""}`}
              onClick={() => { if (!a.busy) { setScenario(s.id); setRun(null); setAfter(null); setIdx(0); } }}>
              <span className="scen-ic"><Icon name={SCEN_ICON[s.id]} size={17} /></span>
              <span className="scen-t"><b>{s.title}</b><span>{s.attack}</span></span>
            </button>
          ))}
          {info && (
            <div className="scen-info">
              <span className="xs muted">Faiblesse étudiée</span><span>{info.vulnerability}</span>
              {!beginner && <><span className="xs muted" style={{ marginTop: 6 }}>Conditions initiales</span><span>{info.initial}</span></>}
            </div>
          )}
        </div>

        <section className="panel lab-stage">
          <div className="panel-h">
            <div><h3>{info?.title || "Laboratoire"}</h3><div className="sub">Environnement isolé · trafic simulé · aucune machine externe visée</div></div>
            <div className="spacer" />
            <Tech>
              <div className="seg sm" title="Règles appliquées au début de l'expérience">
                <button className={fromBase ? "on" : ""} onClick={() => setFromBase(true)}>Règles de base</button>
                <button className={!fromBase ? "on" : ""} onClick={() => setFromBase(false)}>Règles actives</button>
              </div>
            </Tech>
            <span className="tag neutral"><span className="dot" style={{ color: "var(--warn)" }} />Simulation</span>
            {run && playing && <Button size="sm" variant="ghost" icon="skip" onClick={() => setIdx(after ? series.length - 1 : attackEnd)}>Passer</Button>}
            <Button size="sm" variant="primary" icon={run ? "refresh" : "play"} onClick={start} disabled={a.busy}>
              {a.busy && !run ? "Préparation…" : run ? "Relancer" : "Lancer le scénario"}
            </Button>
          </div>
          <div className="stepper" aria-label="Étapes">
            {STEPS.map((s, i) => (
              <div key={s} className={`st ${i < step ? "done" : i === step ? "now" : ""}`}><i />{s}</div>
            ))}
          </div>
          <div className="lab-canvas">
            <AttackScene scenario={scenario} point={cur} phase={run ? phase : "baseline"} detected={detected} protectedNow={protectedNow} />
            {!run && !a.busy && <div className="lab-hint">Choisissez un scénario, puis lancez-le. Le réseau tourne d'abord normalement.</div>}
            {a.busy && !run && <div className="lab-hint"><span className="spin" />Simulation de 60 secondes de trafic…</div>}
          </div>
          <div className="lab-kpis">
            <Kpi label={<Term k="latency">Latence</Term>} v={cur?.latency_ms} u="ms" warn={50} crit={100} />
            <Kpi label={<Term k="loss">Pertes</Term>} v={cur?.loss_pct} u="%" d={2} warn={1} crit={5} />
            <Kpi label={<Term k="upf_util">Charge UPF</Term>} v={cur ? cur.upf_util * 100 : null} u="%" d={0} warn={80} crit={100} />
            <Kpi label="Trafic suspect" v={cur?.suspicious} u={scenario === "intrusion" ? "req/s" : "Mbit/s"} warn={1} crit={50} />
            <div className="lab-clock num">{cur ? `t = ${cur.t} s` : "t = 0 s"}</div>
          </div>
          <div className="console" aria-live="polite">
            {logs.length === 0 ? <div className="muted">Journal en attente…</div> : logs.map((l, i) => (
              <motion.div key={`${l.t}-${l.message}`} initial={i === 0 ? { opacity: 0, y: -4 } : false} animate={{ opacity: 1, y: 0 }}>
                <span className="muted">{String(l.t).padStart(3, " ")} s</span><span className={`comp ${l.level}`}>{l.component}</span>{l.message}
              </motion.div>
            ))}
          </div>
        </section>
      </div>

      <AnimatePresence initial={false}>
        {run && detected && (
          <motion.div key="det" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25, ease: EASE }}>
            <Detection run={run} navigate={navigate} />
          </motion.div>
        )}
        {awaiting && (
          <motion.div key="prop" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.25, ease: EASE }}>
            <Panel title="Protection proposée" sub="Rien n'est appliqué sans votre confirmation · retour arrière possible">
              <div className="stack" style={{ gap: 10 }}>
                {run.proposals.map((p, i) => (
                  <label key={i} className="proposal">
                    <input type="checkbox" checked={accept.includes(i)} onChange={(e) => setAccept(e.target.checked ? [...accept, i] : accept.filter((x) => x !== i))} />
                    <span><b>{p.title}</b><span className="xs muted">{p.evidence}</span>
                      <Tech>{p.rule && <code className="mono xs">{p.rule.action} {p.rule.proto} src {p.rule.src} → {p.rule.dst}{p.rule.limit_pps ? ` · ${p.rule.limit_pps} paquets/s` : ""}</code>}</Tech>
                    </span>
                  </label>
                ))}
                <div className="row tight">
                  <Button variant="primary" icon="shieldcheck" disabled={!accept.length || a.busy} onClick={() => setConfirm(true)}>Appliquer la protection</Button>
                  <Button variant="ghost" disabled={a.busy} onClick={() => mitigate([])}>Continuer sans protection</Button>
                </div>
              </div>
            </Panel>
          </motion.div>
        )}
        {after && done && (
          <motion.div key="res" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3, ease: EASE }}>
            <Panel title={after.applied.length ? "Résultat de la protection" : "Sans protection"}
              sub={`Moyennes sur les ${after.comparison.after?.window_s ?? 25} dernières secondes de chaque phase · ${after.comparison.origin}`}
              actions={<div className="row tight">
                {after.ledger_event_id && <Button size="sm" icon="blockchain" onClick={() => navigate(`/blockchain?event=${after.ledger_event_id}`)}>Preuve blockchain</Button>}
                {after.applied.length > 0 && !after.rolledBack && <Button size="sm" variant="ghost" onClick={rollback} disabled={a.busy}>Annuler (retour v{after.previous_version})</Button>}
                {after.rolledBack && <span className="tag neutral">Règles revenues à v{after.previous_version}</span>}
                <Button size="sm" variant="ghost" onClick={goRules}>Voir les règles</Button>
              </div>}>
              <BeforeAfter cmp={after.comparison} suspiciousUnit={after.comparison.units?.suspicious} />
              <Learn><p className="small muted" style={{ marginTop: 14 }}>
                {after.applied.length ? "Les barres vertes montrent le réseau après la protection : elles doivent revenir près de la référence grise."
                  : "Sans protection, l'attaque continue : les valeurs restent dégradées."}</p></Learn>
            </Panel>
          </motion.div>
        )}
      </AnimatePresence>

      <More label="Sur le laboratoire réel (avec l'étudiant B)">
        <RealLab />
      </More>

      <Modal open={confirm} title="Appliquer la protection ?" onClose={() => setConfirm(false)}
        actions={<><Button onClick={() => setConfirm(false)}>Annuler</Button><Button variant="primary" onClick={() => mitigate(accept)}>Confirmer</Button></>}>
        <p className="small" style={{ margin: 0 }}>Une nouvelle version des règles sera créée. L'ancienne reste disponible pour un retour arrière.
          La décision est enregistrée dans la blockchain.</p>
      </Modal>
    </div>
  );
}

function Kpi({ label, v, u, d = 1, warn, crit }) {
  const tone = v == null ? "" : v >= crit ? "crit" : v >= warn ? "warn" : "";
  return (
    <div className={`kpi ${tone}`}>
      <span className="xs muted">{label}</span>
      <b className="num">{v == null ? "—" : fmt(v, d)}<span className="unit">{u}</span></b>
    </div>
  );
}

function Detection({ run, navigate }) {
  const dets = run.detections.filter((d) => d.phase === "attack");
  const firstAi = dets.find((d) => d.score != null);
  const groups = {};
  dets.forEach((d) => { const k = `${d.detector}|${d.category}`; groups[k] = groups[k] || { ...d, n: 0 }; groups[k].n += 1; });
  const delay = run.detection.detection_t - run.phases.attack[0];
  return (
    <Panel title="Détection" sub={`Premier signal ${delay} s après le début de l'attaque`}
      actions={run.alert_ledger_event_id && <Button size="sm" icon="blockchain" onClick={() => navigate(`/blockchain?event=${run.alert_ledger_event_id}`)}>Alerte enregistrée</Button>}>
      <div className="det-grid">
        <div className="stack" style={{ gap: 8 }}>
          {Object.values(groups).map((g) => (
            <div key={`${g.detector}${g.category}`} className="det-row">
              <span className={`tag ${g.category === "unclassified" ? "neutral" : "warn"}`}>{run.categories[g.category]}</span>
              <span className="xs muted">{g.detector === "IA" ? `IA${g.basis === "modèle + règle" ? " + règle d'interprétation" : ""}` : g.detector}</span>
              <span className="xs muted">· {g.n} signal{g.n > 1 ? "aux" : ""}</span>
            </div>
          ))}
        </div>
        {firstAi && (
          <div>
            <div className="row between xs"><Term k="anomaly_score">Score d'anomalie</Term><b className="num">{fmt(firstAi.score, 3)} / seuil {fmt(firstAi.threshold, 3)}</b></div>
            <div className="score-bar"><i style={{ width: `${Math.min(100, (100 * firstAi.score) / Math.max(firstAi.score, firstAi.threshold * 2))}%` }} />
              <em style={{ left: `${Math.min(100, (100 * firstAi.threshold) / Math.max(firstAi.score, firstAi.threshold * 2))}%` }} /></div>
          </div>
        )}
      </div>
      <div className="note" style={{ marginTop: 12 }}>Suspicion, pas une attaque confirmée : il faut une preuve supplémentaire (journaux, capture de trafic).</div>
    </Panel>
  );
}

function RealLab() {
  const [win, setWin] = useState({ b0: "", b1: "", a0: "", a1: "" });
  const [res, setRes] = useState(null);
  const a = useAsync();
  const iso = (v) => (v ? new Date(v).toISOString() : "");
  return (
    <div className="stack" style={{ gap: 14 }}>
      <div className="cols-2">
        <div className="small">
          <b>1. DoS contrôlé</b> (VM2, durée limitée, vers la passerelle du laboratoire uniquement)
          <pre className="code">bash deploy/security/dos_controlled.sh 10.45.0.1 30</pre>
          <b>2. UE non autorisé</b> (IMSI absent de la base Open5GS)
          <pre className="code">sudo nr-ue -c deploy/security/ue-unauthorized.yaml</pre>
          <b>3. Protection</b> : onglet Protection → Exporter nftables, puis sur VM1
          <pre className="code">sudo nft -f nexus_fw.nft      # retour : sudo nft delete table inet nexus_fw</pre>
        </div>
        <div className="small">
          <b>Avant / après sur les mesures réelles</b>
          <div className="win-grid">
            <span className="muted">Avant</span><input className="input" type="datetime-local" value={win.b0} onChange={(e) => setWin({ ...win, b0: e.target.value })} />
            <input className="input" type="datetime-local" value={win.b1} onChange={(e) => setWin({ ...win, b1: e.target.value })} />
            <span className="muted">Après</span><input className="input" type="datetime-local" value={win.a0} onChange={(e) => setWin({ ...win, a0: e.target.value })} />
            <input className="input" type="datetime-local" value={win.a1} onChange={(e) => setWin({ ...win, a1: e.target.value })} />
          </div>
          <Button size="sm" style={{ marginTop: 8 }} disabled={a.busy || !win.b0 || !win.b1 || !win.a0 || !win.a1}
            onClick={() => a.run(async () => setRes(await api.post("/api/security/real-compare", { before: [iso(win.b0), iso(win.b1)], after: [iso(win.a0), iso(win.a1)] })))}>Comparer</Button>
          <ErrorNote error={a.error} />
          {res && (res.before && res.after ? <div style={{ marginTop: 10 }}><BeforeAfter cmp={res} animate={false} /><div className="xs muted">{res.origin} · {res.note}</div></div>
            : <div className="xs muted" style={{ marginTop: 8 }}>Aucune mesure réelle sur l'une des fenêtres.</div>)}
        </div>
      </div>
    </div>
  );
}

// ======================================================================= protection
function Protection({ onChange }) {
  const { data, reload, error } = usePoll(() => api.get("/api/security/rules"), 0);
  const a = useAsync();
  const [form, setForm] = useState({ action: "deny", proto: "udp", src: "", dst: "", dport: "", limit_pps: "", comment: "" });
  const [adding, setAdding] = useState(false);
  const done = async () => { await reload(); onChange?.(); };
  const patch = (id, body) => a.run(async () => { await api.patch(`/api/security/rules/${id}`, body); await done(); });
  const acl = (body) => a.run(async () => { await api.patch("/api/security/acl", body); await done(); });
  const add = () => a.run(async () => {
    await api.post("/api/security/rules", { ...form, src: form.src || "any", dst: form.dst || "any",
      dport: form.dport ? Number(form.dport) : null, limit_pps: form.limit_pps ? Number(form.limit_pps) : null });
    setAdding(false); setForm({ action: "deny", proto: "udp", src: "", dst: "", dport: "", limit_pps: "", comment: "" }); await done();
  });
  if (!data) return <ErrorNote error={error} />;
  const r = data.rules;
  const blocked = r.acl.subscribers.filter((s) => s.status === "blocked");
  return (
    <div className="stack">
      <ErrorNote error={a.error} />
      <Panel title={<span><Term k="firewall">Firewall</Term> · version {data.version}</span>}
          sub="Première règle qui correspond · politique par défaut : autoriser"
          actions={<div className="row tight">
            <a className="btn sm" href={api.url("/api/security/nftables")} download="nexus_fw.nft"><Icon name="download" size={15} />Exporter nftables</a>
            <Button size="sm" variant="primary" icon="plus" onClick={() => setAdding(!adding)}>Règle</Button>
          </div>} flush>
          <div className="scroll-x"><table className="table rules">
            <thead><tr><th>#</th><th>Action</th><th>Protocole</th><th>Flux</th><th>Rôle</th><th /></tr></thead>
            <tbody>
              {r.firewall.map((x, i) => (
                <tr key={x.id} className={x.enabled ? "" : "off"}>
                  <td className="num muted">{i + 1}<div className="xs mono">{x.id}</div></td>
                  <td><span className={`tag ${ACTION[x.action][0]}`}>{ACTION[x.action][1]}{x.limit_pps ? ` ${fmt(x.limit_pps, 0)}/s` : ""}</span></td>
                  <td className="mono">{x.proto}</td>
                  <td className="mono">{x.src} → {x.dst}{x.dport ? ` :${x.dport}` : ""}</td><td className="small muted">{x.comment}</td>
                  <td className="r">
                    <div className="row tight" style={{ justifyContent: "flex-end", flexWrap: "nowrap" }}>
                      <label className="switch" title={x.enabled ? "Désactiver" : "Activer"}>
                        <input type="checkbox" checked={x.enabled} onChange={() => patch(x.id, { enabled: !x.enabled })} /><i />
                      </label>
                      <button className="btn sm icon ghost" aria-label="Monter" disabled={i === 0} onClick={() => patch(x.id, { move: -1 })}><Icon name="chevron" size={14} style={{ transform: "rotate(-90deg)" }} /></button>
                      {x.origin !== "base" && <button className="btn sm icon ghost" aria-label="Supprimer" onClick={() => patch(x.id, { delete: true })}><Icon name="x" size={14} /></button>}
                    </div>
                  </td>
                </tr>
              ))}
              {adding && (
                <tr className="add-row">
                  <td />
                  <td><select value={form.action} onChange={(e) => setForm({ ...form, action: e.target.value })}><option value="deny">Bloquer</option><option value="limit">Limiter</option><option value="allow">Autoriser</option></select></td>
                  <td><select value={form.proto} onChange={(e) => setForm({ ...form, proto: e.target.value })}>{["udp", "tcp", "icmp", "sctp", "any"].map((p) => <option key={p}>{p}</option>)}</select></td>
                  <td><div className="row tight" style={{ flexWrap: "nowrap" }}>
                    <input className="input" placeholder="source 10.45.0.0/16" value={form.src} onChange={(e) => setForm({ ...form, src: e.target.value })} />
                    <input className="input" placeholder="destination" value={form.dst} onChange={(e) => setForm({ ...form, dst: e.target.value })} />
                    <input className="input" style={{ width: 70 }} placeholder="port" value={form.dport} onChange={(e) => setForm({ ...form, dport: e.target.value })} /></div></td>
                  <td>{form.action === "limit"
                    ? <input className="input" placeholder="paquets/s" value={form.limit_pps} onChange={(e) => setForm({ ...form, limit_pps: e.target.value })} />
                    : <input className="input" placeholder="commentaire" value={form.comment} onChange={(e) => setForm({ ...form, comment: e.target.value })} />}</td>
                  <td className="r"><Button size="sm" variant="primary" onClick={add} disabled={a.busy}>Ajouter</Button></td>
                </tr>
              )}
            </tbody>
          </table></div>
        </Panel>
        <div className="cols-3 sec-cards">
          <PacketTester version={data.version} />
          <Panel title={<Term k="acl">ACL</Term>} sub="Abonnés et flux autorisés">
            <div className="stack" style={{ gap: 12 }}>
              <div className="row between"><span className="small"><Term k="spoofing">Anti-usurpation</Term> (source = adresse de session)</span>
                <label className="switch"><input type="checkbox" checked={!!r.anti_spoofing} onChange={() => acl({ anti_spoofing: !r.anti_spoofing })} /><i /></label></div>
              <div className="row between"><span className="small">Limite d'enregistrement par IMSI</span>
                <select value={r.acl.registration_limit_per_min || 0} onChange={(e) => acl({ registration_limit_per_min: Number(e.target.value) })}>
                  <option value={0}>Aucune</option><option value={5}>5 / min</option><option value={10}>10 / min</option><option value={30}>30 / min</option></select></div>
              <KV rows={[["Abonnés autorisés", r.acl.subscribers.length - blocked.length], ["IMSI inconnu", r.acl.unknown_imsi === "reject" ? "rejeté par l'UDM" : r.acl.unknown_imsi]]} />
              {blocked.length > 0 && (
                <div><div className="xs muted" style={{ marginBottom: 4 }}>IMSI bloqués</div>
                  {blocked.map((s) => (
                    <div key={s.imsi} className="row between"><span className="mono">{s.imsi.slice(0, 5)}•••••{s.imsi.slice(-3)}</span>
                      <Button size="sm" variant="ghost" onClick={() => acl({ subscriber: { imsi: s.imsi, status: "authorized" } })}>Débloquer</Button></div>
                  ))}</div>
              )}
              <Tech><div><div className="xs muted" style={{ marginBottom: 4 }}>Flux autorisés par slice</div>
                {r.acl.slice_flows.map((f) => <div key={f.slice} className="row between small"><span>{f.slice}</span><span className="mono">{f.allow}</span></div>)}</div></Tech>
            </div>
          </Panel>
          <Panel title="Versions" sub="Chaque modification crée une version">
            <div className="stack" style={{ gap: 6 }}>
              {data.versions.slice(0, 6).map((v) => (
                <div key={v.version} className="row between small">
                  <span className="ver-line" title={v.reason}><b className="num">v{v.version}</b> <span className="muted">{time(v.ts)} · {v.reason}</span></span>
                  {v.active ? <span className="tag ok">active</span>
                    : <Button size="sm" variant="ghost" disabled={a.busy} onClick={() => a.run(async () => { await api.post("/api/security/rollback", { version: v.version }); await done(); })}>Restaurer</Button>}
                </div>
              ))}
              <Button size="sm" variant="ghost" onClick={() => a.run(async () => { await api.post("/api/security/reset"); await done(); })}>Revenir à la configuration de base</Button>
            </div>
          </Panel>
        </div>
    </div>
  );
}

const PRESETS = [
  ["Flot UDP d'un UE", { src: "10.45.0.14", dst: "10.45.0.1", proto: "udp", dport: 9 }],
  ["Paquet usurpé", { src: "10.45.0.4", dst: "203.0.113.10", proto: "udp", dport: 53, session_ip: "10.45.0.14" }],
  ["IMSI inconnu", { src: "192.168.163.128", dst: "192.168.163.129", proto: "sctp", dport: 38412, imsi: "999700000000099" }],
  ["Capteur mMTC → web", { src: "10.45.0.6", dst: "203.0.113.10", proto: "tcp", dport: 443, slice: "mMTC" }],
];

function PacketTester({ version }) {
  const [p, setP] = useState(PRESETS[0][1]);
  const [res, setRes] = useState(null);
  const a = useAsync();
  const test = (pk = p) => a.run(async () => setRes(await api.post("/api/security/test-packet", pk)));
  useEffect(() => { setRes(null); }, [version]);
  const v = res && ACTION[res.verdict === "deny" ? "deny" : res.verdict === "limit" ? "limit" : "allow"];
  return (
    <Panel title="Tester un paquet" sub="Quelle règle s'applique ?">
      <div className="row tight" style={{ marginBottom: 10 }}>
        {PRESETS.map(([l, pk]) => <button key={l} className="chip" onClick={() => { setP(pk); test(pk); }}>{l}</button>)}
      </div>
      <div className="pkt-grid">
        {["src", "dst", "proto", "dport"].map((k) => (
          <input key={k} className="input mono" placeholder={k} value={p[k] ?? ""} onChange={(e) => setP({ ...p, [k]: k === "dport" ? (e.target.value ? Number(e.target.value) : undefined) : e.target.value })} />
        ))}
      </div>
      <div className="row between" style={{ marginTop: 10 }}>
        <Button size="sm" onClick={() => test()} disabled={a.busy}>Tester</Button>
        <AnimatePresence mode="wait">
          {res && (
            <motion.div key={res.rule + res.verdict} className="row tight" initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.18 }}>
              <span className={`tag ${v[0]}`}>{v[1]}</span><span className="mono xs">{res.rule}</span>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
      {res && <div className="xs muted" style={{ marginTop: 6 }}>{res.reason}</div>}
    </Panel>
  );
}

// ======================================================================= journal
function Journal() {
  const { navigate } = useRouter();
  const [origin, setOrigin] = useState("");
  const { data: logs } = usePoll(() => api.get("/api/security/logs" + qs({ limit: 150, origin })), 5000, [origin]);
  const { data: mits } = usePoll(() => api.get("/api/security/mitigations"), 8000);
  return (
    <div className="split wide-l">
      <Panel title="Journaux de sécurité" flush actions={
        <div className="seg sm">{[["", "Tous"], ["real", "Réel"], ["simulation", "Simulé"]].map(([v, l]) => (
          <button key={v} className={origin === v ? "on" : ""} onClick={() => setOrigin(v)}>{l}</button>))}</div>}>
        <div className="scroll" style={{ maxHeight: 560 }}>
          {!logs?.length ? <Empty>Aucun événement. Lancez un scénario ou démarrez le collecteur sur la VM Open5GS.</Empty> : (
            <table className="table">
              <tbody>{logs.map((l) => (
                <tr key={l.id}>
                  <td className="muted num" style={{ width: 80 }}>{time(l.ts)}</td>
                  <td style={{ width: 64 }}><span className={`comp ${l.level}`}>{l.component}</span></td>
                  <td className="small">{l.message}</td>
                  <td className="r"><span className={`tag ${l.origin === "real" ? "ok" : "neutral"}`}>{l.origin === "real" ? "réel" : "simulé"}</span></td>
                </tr>))}</tbody>
            </table>
          )}
        </div>
      </Panel>
      <Panel title="Mitigations" sub="Historique des décisions de l'opérateur">
        {!mits?.length ? <Empty>Aucune mitigation pour l'instant.</Empty> : (
          <div className="stack" style={{ gap: 10 }}>
            {mits.map((m) => {
              const b = m.before_after?.before, af = m.before_after?.after;
              return (
                <div key={m.id} className="mit">
                  <div className="row between">
                    <b className="small">{({ dos: "DoS", spoofing: "Usurpation", intrusion: "UE non autorisé" })[m.scenario] || m.scenario}</b>
                    <span className={`tag ${m.status === "appliquée" ? "ok" : "neutral"}`}>{m.status}</span>
                  </div>
                  <div className="xs muted">{time(m.ts)} · v{m.previous_version} → v{m.ruleset_version}</div>
                  {b && af && <div className="xs" style={{ marginTop: 4 }}>Latence {fmt(b.latency_ms)} → <b>{fmt(af.latency_ms)}</b> ms · pertes {fmt(b.loss_pct, 2)} → <b>{fmt(af.loss_pct, 2)}</b> %</div>}
                  {m.ledger_event_id && <button className="link-btn xs" onClick={() => navigate(`/blockchain?event=${m.ledger_event_id}`)}>Preuve blockchain</button>}
                </div>
              );
            })}
          </div>
        )}
      </Panel>
    </div>
  );
}
