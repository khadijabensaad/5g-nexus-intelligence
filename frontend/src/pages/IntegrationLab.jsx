import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { api } from "../lib/api";
import { useAsync, usePoll } from "../lib/live";
import { useRouter } from "../lib/router";
import { Button, EASE, Empty, ErrorNote, Panel } from "../components/ui";
import { Icon } from "../components/Icon";
import { Ring } from "../components/charts";
import BeforeAfter from "../security/BeforeAfter";

const PHASES = [["Accès au réseau", 1, 4], ["Trafic et IA", 5, 8], ["Sécurité", 9, 12], ["Preuve", 13, 15]];
const SRC = { "réel": "ok", jumeau: "info", "simulé": "warn", "opérateur": "neutral" };
const ICON = { done: "check", running: "refresh", waiting_operator: "clock", warning: "anomaly", failed: "x", pending: "dot3" };

export default function IntegrationLab() {
  const { navigate } = useRouter();
  const [scenario, setScenario] = useState("dos");
  const [rid, setRid] = useState(null);
  const [final, setFinal] = useState(null);
  const a = useAsync();
  const { data: latest } = usePoll(() => api.get("/api/integration/runs/latest"), 0);
  const { data: live } = usePoll(() => (rid ? api.get(`/api/integration/runs/${rid}`) : Promise.resolve(null)), 600, [rid]);
  const run = live || final || latest;
  const running = run && (run.status === "running" || run.status === "waiting_operator");
  useEffect(() => { if (live && (live.status === "done" || live.status === "failed")) { setFinal(live); setRid(null); } }, [live]);
  // une exécution déjà en cours (autre onglet, retour sur la page) est suivie automatiquement
  useEffect(() => { if (latest && !rid && (latest.status === "running" || latest.status === "waiting_operator")) setRid(latest.run_id); }, [latest]); // eslint-disable-line

  const start = () => a.run(async () => { const r = await api.post("/api/integration/runs", { scenario }); setFinal(null); setRid(r.run_id); });
  const confirm = (accept) => a.run(async () => { await api.post(`/api/integration/runs/${run.run_id}/confirm`, { accept }); setRid(run.run_id); });
  const doneN = run ? run.steps.filter((s) => s.status === "done").length : 0;
  const cmp = run?.steps.find((s) => s.key === "compare")?.data?.comparison;
  const verdict = run?.steps.find((s) => s.key === "verify")?.data?.verdict;
  const bySrc = {};
  (run?.steps || []).forEach((s) => { if (s.source) bySrc[s.source] = (bySrc[s.source] || 0) + 1; });

  return (
    <div className="stack">
      <ErrorNote error={a.error} />
      <div className="split wide-l">
        <Panel title="Scénario intégré" sub="Du terminal à la preuve blockchain, en 15 étapes"
          actions={<div className="row tight">
            <select value={scenario} onChange={(e) => setScenario(e.target.value)} disabled={running} aria-label="Attaque contrôlée">
              <option value="dos">Attaque : DoS contrôlé</option><option value="spoofing">Attaque : usurpation</option><option value="intrusion">Attaque : UE non autorisé</option>
            </select>
            <Button variant="primary" icon="play" onClick={start} disabled={a.busy || running}>{running ? "En cours…" : run ? "Relancer" : "Lancer"}</Button>
          </div>}>
          {!run ? <Empty title="Aucune exécution">Lancez le scénario : chaque étape affiche sa preuve et sa source.</Empty> : (
            <div className="itl">
              {PHASES.map(([title, a0, a1]) => (
                <div key={title} className="itl-phase">
                  <div className="itl-ph">{title}</div>
                  {run.steps.filter((s) => s.n >= a0 && s.n <= a1).map((s) => (
                    <motion.div key={s.n} layout className={`itl-step ${s.status}`} initial={false}
                      animate={{ opacity: s.status === "pending" ? 0.5 : 1 }} transition={{ duration: 0.25, ease: EASE }}>
                      <div className="itl-n">{s.status === "pending" ? s.n : <Icon name={ICON[s.status]} size={14} />}</div>
                      <div className="itl-b">
                        <div className="row between"><b>{s.title}</b>{s.source && <span className={`tag ${SRC[s.source] || "neutral"}`}>{s.source}</span>}</div>
                        {s.evidence && <div className="small muted">{s.evidence}</div>}
                        {s.status === "waiting_operator" && (
                          <div className="row tight" style={{ marginTop: 8 }}>
                            <Button size="sm" variant="primary" icon="shieldcheck" onClick={() => confirm(true)} disabled={a.busy}>Confirmer la mitigation</Button>
                            <Button size="sm" variant="ghost" onClick={() => confirm(false)} disabled={a.busy}>Refuser</Button>
                          </div>
                        )}
                        {s.links?.length > 0 && s.status !== "pending" && (
                          <div className="row tight" style={{ marginTop: 4 }}>{s.links.map((l) => <button key={l.to} className="link-btn xs" onClick={() => navigate(l.to)}>{l.label}</button>)}</div>
                        )}
                      </div>
                    </motion.div>
                  ))}
                </div>
              ))}
            </div>
          )}
        </Panel>
        <div className="stack">
          <Panel title="Avancement">
            <div className="row" style={{ gap: 18 }}>
              <Ring value={doneN / 15} size={92} label={`${doneN}/15`} />
              <div className="stack" style={{ gap: 6 }}>
                {Object.entries(bySrc).map(([k, n]) => <div key={k} className="row tight small"><span className={`tag ${SRC[k] || "neutral"}`}>{k}</span><span className="muted">{n} étape{n > 1 ? "s" : ""}</span></div>)}
                {run && <div className="xs muted">Mode : {run.mode === "real_5g" ? "réseau réel" : "démonstration"}</div>}
              </div>
            </div>
          </Panel>
          {cmp && <Panel title="Avant / après" sub={cmp.origin}><BeforeAfter cmp={cmp} suspiciousUnit={cmp.units?.suspicious} compact /></Panel>}
          {verdict && (
            <div className={`verdict ${verdict === "INTÈGRE" ? "ok" : verdict === "FALSIFICATION DÉTECTÉE" ? "crit" : "warn"}`}>
              <Icon name="shieldcheck" size={20} /><div><b>{verdict}</b><div className="xs">Décision de mitigation vérifiée dans le registre.</div></div>
            </div>
          )}
          <Panel title="Lire les sources">
            <div className="stack small" style={{ gap: 6 }}>
              <div><span className="tag ok">réel</span> constaté sur le laboratoire ou dans le registre</div>
              <div><span className="tag info">jumeau</span> jumeau numérique (mode démonstration)</div>
              <div><span className="tag warn">simulé</span> laboratoire de sécurité isolé</div>
              <div><span className="tag neutral">opérateur</span> décision humaine</div>
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}
