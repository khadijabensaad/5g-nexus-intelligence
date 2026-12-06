import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { api } from "../lib/api";
import { usePoll } from "../lib/live";
import { useRouter } from "../lib/router";
import { useBeginner } from "../lib/mode";
import { Button, EASE, ErrorNote, KV } from "../components/ui";
import { Icon } from "../components/Icon";
import { time } from "../lib/format";
import { SceneBoundary, webglAvailable } from "../twin/Twin";
import ArchMap2D from "../arch/ArchMap2D";
import { FILTERS, LAYERS, STATUS, highlight, makeResolver } from "../arch/model";

const ArchScene = lazy(() => import("../arch/ArchScene"));

export default function Architecture() {
  const { query, navigate } = useRouter();
  const beginner = useBeginner();
  const { data, error } = usePoll(() => api.get("/api/architecture"), 8000);
  const [view, setView] = useState(() => {
    try { const s = localStorage.getItem("nx.arch.view"); return s === "2d" || !webglAvailable() ? "2d" : (s || "3d"); } catch { return "2d"; }
  });
  const [why2d, setWhy2d] = useState(() => (webglAvailable() ? null : "WebGL indisponible dans ce navigateur : vue 2D."));
  const [lowPower, setLowPower] = useState(false);
  const [filter, setFilter] = useState(null);
  const [hidden, setHidden] = useState(() => new Set());
  const [selected, setSelected] = useState(query.get("select") || query.get("ue"));
  const [linksOf, setLinksOf] = useState(query.get("links") ? query.get("select") : null);
  const [flowKey, setFlowKey] = useState(query.get("flow"));
  const [stepIdx, setStepIdx] = useState(0);
  const [playing, setPlaying] = useState(!!query.get("flow"));
  const focusUe = query.get("ue");
  useEffect(() => { try { localStorage.setItem("nx.arch.view", view); } catch { /* indisponible */ } }, [view]);

  const flow = flowKey && data?.flows?.[flowKey];
  const step = flow ? flow.steps[stepIdx] : null;
  useEffect(() => {
    if (!playing || !flow) return undefined;
    const t = setTimeout(() => {
      if (stepIdx < flow.steps.length - 1) setStepIdx(stepIdx + 1); else setPlaying(false);
    }, 1700);
    return () => clearTimeout(t);
  }, [playing, stepIdx, flow]);

  const resolve = useMemo(() => (data ? makeResolver(data.nodes, focusUe || (selected?.startsWith("ue") ? selected : null)) : (x) => x), [data, focusUe, selected]);
  const hl = useMemo(() => (data ? highlight({ nodes: data.nodes, edges: data.edges, filter, linksOf, step, resolve }) : null),
    [data, filter, linksOf, step, resolve]);
  const node = data?.nodes.find((n) => n.id === selected);

  const startFlow = (k) => { setFlowKey(k || null); setStepIdx(0); setPlaying(!!k); setLinksOf(null); setFilter(null); };
  const toggleLayer = (k) => { const s = new Set(hidden); s.has(k) ? s.delete(k) : s.add(k); setHidden(s); };
  const common = { data, hl, hidden, selected, onSelect: (id) => { setSelected(id); if (!id) setLinksOf(null); }, step, resolve };

  if (!data) return <div className="arch"><ErrorNote error={error} />{!error && <div className="empty" style={{ paddingTop: 120 }}>Chargement de l'architecture…</div>}</div>;
  return (
    <div className="arch">
      <div className="arch-bar">
        <div className="seg sm">
          <button className={view === "3d" ? "on" : ""} onClick={() => { if (webglAvailable()) { setView("3d"); setWhy2d(null); } }} disabled={!webglAvailable()}>3D</button>
          <button className={view === "2d" ? "on" : ""} onClick={() => setView("2d")}>2D</button>
        </div>
        <select value={flowKey || ""} onChange={(e) => startFlow(e.target.value)} aria-label="Procédure">
          <option value="">Procédure…</option>
          {Object.entries(data.flows).map(([k, f]) => <option key={k} value={k}>{f.title}</option>)}
        </select>
        <div className="chips">
          {FILTERS.map((f) => (
            <button key={f.key} className={`chip ${filter === f.key ? "on" : ""}`} onClick={() => { setFilter(filter === f.key ? null : f.key); setFlowKey(null); setLinksOf(null); }}>{f.label}</button>
          ))}
        </div>
        <details className="layers-pop">
          <summary className="btn sm ghost"><Icon name="layers" size={15} />Couches</summary>
          <div className="pop">
            {LAYERS.map((l) => (
              <label key={l.key} className="row tight small"><input type="checkbox" checked={!hidden.has(l.key)} onChange={() => toggleLayer(l.key)} />{l.label}</label>
            ))}
          </div>
        </details>
      </div>

      <div className={`arch-stage ${node ? "with-insp" : ""}`}>
        {view === "3d" ? (
          <SceneBoundary onError={(e) => { setWhy2d(`La 3D n'a pas pu démarrer (${e?.message || "WebGL"}).`); setView("2d"); }}>
            <Suspense fallback={<div className="empty" style={{ paddingTop: 120 }}>Chargement de la scène 3D…</div>}>
              <ArchScene {...common} lowPower={lowPower} onLowPower={() => setLowPower(true)} />
            </Suspense>
          </SceneBoundary>
        ) : <ArchMap2D {...common} />}

        <div className="arch-legend">
          {["verified", "declared", "simulated", "illustrative"].map((k) => (
            <span key={k}><i style={{ background: STATUS[k].color }} className={STATUS[k].dash ? "dash" : ""} />{STATUS[k].label}</span>
          ))}
        </div>
        {(why2d || lowPower) && <div className="arch-note">{why2d || "Rendu logiciel détecté : passez en 2D si la scène est lente."}</div>}

        <AnimatePresence>
          {flow && (
            <motion.div className="flowbar" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 10 }} transition={{ duration: 0.2, ease: EASE }}>
              <div className="row between">
                <b>{flow.title}</b>
                <div className="row tight">
                  <button className="btn sm icon ghost" aria-label="Étape précédente" disabled={stepIdx === 0} onClick={() => { setPlaying(false); setStepIdx(stepIdx - 1); }}><Icon name="chevron" size={14} style={{ transform: "rotate(180deg)" }} /></button>
                  <button className="btn sm icon ghost" aria-label={playing ? "Pause" : "Lecture"} onClick={() => { if (stepIdx >= flow.steps.length - 1) setStepIdx(0); setPlaying(!playing); }}><Icon name={playing ? "pause" : "play"} size={14} /></button>
                  <button className="btn sm icon ghost" aria-label="Étape suivante" disabled={stepIdx >= flow.steps.length - 1} onClick={() => { setPlaying(false); setStepIdx(stepIdx + 1); }}><Icon name="chevron" size={14} /></button>
                  <button className="btn sm icon ghost" aria-label="Fermer" onClick={() => startFlow(null)}><Icon name="x" size={14} /></button>
                </div>
              </div>
              <AnimatePresence mode="wait">
                <motion.div key={stepIdx} className="flow-step" initial={{ opacity: 0, x: 6 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -6 }} transition={{ duration: 0.16 }}>
                  <span className="num muted">{stepIdx + 1}/{flow.steps.length}</span>
                  <b>{nodeLabel(data, resolve(step.from))} → {nodeLabel(data, resolve(step.to))}</b>
                  <span>{step.label}</span>
                  <span className="tag neutral">{step.proto}</span>
                </motion.div>
              </AnimatePresence>
              <div className="flow-dots">{flow.steps.map((_, i) => <i key={i} className={i < stepIdx ? "done" : i === stepIdx ? "now" : ""} onClick={() => { setPlaying(false); setStepIdx(i); }} />)}</div>
            </motion.div>
          )}
        </AnimatePresence>

        <AnimatePresence>
          {node && (
            <motion.aside key={node.id} className="panel inspector" initial={{ opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 12 }} transition={{ duration: 0.2, ease: EASE }}>
              <NodeInspector node={node} data={data} beginner={beginner} onClose={() => setSelected(null)}
                onLinks={() => setLinksOf(linksOf === node.id ? null : node.id)} linksOn={linksOf === node.id}
                onFlow={startFlow} navigate={navigate} />
            </motion.aside>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}

const nodeLabel = (data, id) => data.nodes.find((n) => n.id === id)?.label || id;
const FACT = { host: "Machine", ip: "Adresse", source: "Source", ue_gateway: "Passerelle des UE", systemd: "Service", config: "Configuration",
  amf: "AMF visé", plmn: "PLMN", note: "Note", imsi: "IMSI", slice: "Slice", gnb: "gNB", state: "État", "passerelle UE": "Passerelle des UE" };
const FLOW_OF = { ue: "registration", gnb: "handover", amf: "registration", ausf: "authentication", udm: "authentication",
  udr: "authentication", smf: "session", upf: "data", pcf: "session", nssf: "slicing", fw: "security", security: "security",
  fabric: "security", dn: "data" };

function NodeInspector({ node, data, beginner, onClose, onLinks, linksOn, onFlow, navigate }) {
  const st = STATUS[node.status];
  const { data: logs } = usePoll(() => api.get(`/api/architecture/nodes/${node.id}/logs`), 0, [node.id]);
  const facts = Object.entries(node.facts || {}).filter(([, v]) => v !== null && v !== undefined && v !== "");
  const edges = data.edges.filter((e) => e.from === node.id || e.to === node.id);
  return (
    <>
      <div className="inspector-h">
        <span className="dot" style={{ color: st.color, marginTop: 6 }} />
        <div style={{ flex: 1 }}><h4>{node.label} · {node.name}</h4><div className="xs muted">{st.label}</div></div>
        <button className="btn sm icon ghost" aria-label="Fermer" onClick={onClose}><Icon name="x" size={15} /></button>
      </div>
      <div className="inspector-b">
        <p className="small" style={{ margin: 0 }}>{beginner ? node.role : node.tech}</p>
        {facts.length > 0 && <KV rows={facts.map(([k, v]) => [FACT[k] || k.charAt(0).toUpperCase() + k.slice(1), <span className={/^\d+\.\d+\./.test(String(v)) ? "mono" : ""}>{String(v)}</span>])} />}
        <div>
          <div className="xs muted" style={{ marginBottom: 6 }}>Ports configurés</div>
          {node.ports?.length ? node.ports.map((p, i) => <div key={i} className="mono xs">{p.name} {p.address}{p.port ? `:${p.port}` : ""}</div>)
            : <div className="xs muted">non vérifié (inventaire du collecteur absent)</div>}
        </div>
        {!beginner && node.interfaces?.length > 0 && (
          <div><div className="xs muted" style={{ marginBottom: 6 }}>Interfaces · protocoles</div>
            <div className="row tight">{node.interfaces.map((i) => <span key={i} className="tag neutral">{i}</span>)}</div>
            <div className="xs muted" style={{ marginTop: 6 }}>{node.protocols.join(" · ")}</div></div>
        )}
        {edges.length > 0 && (
          <div><div className="xs muted" style={{ marginBottom: 6 }}>Connexions</div>
            {edges.map((e) => <div key={e.id} className="row between small"><span>{e.iface || "lien"} · {nodeLabel(data, e.from === node.id ? e.to : e.from)}</span><span className="xs muted">{e.proto}</span></div>)}</div>
        )}
        {logs?.length > 0 && (
          <div><div className="xs muted" style={{ marginBottom: 6 }}>Journaux récents</div>
            {logs.map((l, i) => <div key={i} className="xs"><span className="muted">{time(l.ts)} </span>{l.message}</div>)}</div>
        )}
        <div className="row tight">
          {FLOW_OF[node.type] && <Button size="sm" icon="play" onClick={() => onFlow(FLOW_OF[node.type])}>{data.flows[FLOW_OF[node.type]].title}</Button>}
          {edges.length > 0 && <Button size="sm" variant={linksOn ? "primary" : ""} onClick={onLinks}>Connexions</Button>}
          {node.type === "ue" && node.status === "simulated" && <Button size="sm" variant="ghost" onClick={() => navigate(`/twin?select=${node.id}`)}>Jumeau</Button>}
          {node.type === "fabric" && <Button size="sm" variant="ghost" onClick={() => navigate("/blockchain")}>Blockchain</Button>}
          {(node.type === "fw" || node.type === "security") && <Button size="sm" variant="ghost" onClick={() => navigate("/security")}>Security Center</Button>}
        </div>
      </div>
    </>
  );
}
