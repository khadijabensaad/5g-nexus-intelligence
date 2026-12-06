import { Component, lazy, Suspense, useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { useLive, useAsync } from "../lib/live";
import { api } from "../lib/api";
import { useRouter } from "../lib/router";
import { Icon } from "../components/Icon";
import { Button, EASE, KV, Meter, Segmented, SliceTag, StateTag } from "../components/ui";
import { SLICES, SLICE_COLOR, fmt, gnbName, pct, STATE_LABEL } from "../lib/format";
import { HO_LIFETIME, buildScene, handoversFromEvents, makeProjector, predictsHandover, summarize } from "./model";
import TwinMap2D from "./TwinMap2D";

const TwinScene = lazy(() => import("./TwinScene"));

export function webglAvailable() {
  try {
    const c = document.createElement("canvas");
    return !!(window.WebGLRenderingContext && (c.getContext("webgl2") || c.getContext("webgl")));
  } catch { return false; }
}

export class SceneBoundary extends Component {
  constructor(p) { super(p); this.state = { err: null }; }
  static getDerivedStateFromError(err) { return { err }; }
  componentDidCatch(err) { this.props.onError?.(err); }
  render() { return this.state.err ? null : this.props.children; }
}

const LAYERS_DEFAULT = { links: true, traffic: true, labels: true };

/** Jumeau numérique : scène 3D (ou vue 2D), barre d'outils, inspecteur, métriques temps réel. */
export default function Twin({ compact = false, initialSelect = null }) {
  const { snap, events } = useLive();
  const { navigate } = useRouter();
  const [view, setView] = useState(() => {
    const saved = localStorage.getItem("nx.view");
    if (new URLSearchParams(window.location.search).get("view") === "2d") return "2d";
    return saved === "2d" || !webglAvailable() ? "2d" : "3d";
  });
  const [why2d, setWhy2d] = useState(() => (webglAvailable() ? null : "WebGL n'est pas disponible dans ce navigateur."));
  const [lowPower, setLowPower] = useState(false);
  const [selection, setSelection] = useState(initialSelect);
  const [sliceFilter, setSliceFilter] = useState(() => new Set(SLICES));
  const [layers, setLayers] = useState(compact ? { ...LAYERS_DEFAULT, labels: true } : LAYERS_DEFAULT);
  const [handovers, setHandovers] = useState([]);
  const [resetKey, setResetKey] = useState(0);
  const [focus, setFocus] = useState(null);
  const [scenario, setScenario] = useState(false);

  useEffect(() => { try { localStorage.setItem("nx.view", view); } catch { /* ignoré */ } }, [view]);
  useEffect(() => { if (initialSelect) setSelection(initialSelect); }, [initialSelect?.id]); // eslint-disable-line

  const proj = useMemo(() => makeProjector(snap?.area), [snap?.area?.xmin, snap?.area?.xmax, snap?.area?.ymin, snap?.area?.ymax]); // eslint-disable-line
  const scene = useMemo(() => buildScene(snap, proj), [snap, proj]);

  // handovers du tick -> arcs animés
  useEffect(() => {
    if (!snap?.events?.length) return;
    const add = handoversFromEvents(snap.events, performance.now());
    if (add.length) setHandovers((h) => [...h, ...add].slice(-12));
  }, [snap?.t]); // eslint-disable-line
  useEffect(() => {
    if (!handovers.length) return undefined;
    const id = setTimeout(() => setHandovers((h) => h.filter((x) => performance.now() - x.start < HO_LIFETIME)), 400);
    return () => clearTimeout(id);
  }, [handovers]);

  const stats = summarize(snap, events);
  const toggleSlice = (s) => setSliceFilter((f) => {
    const n = new Set(f);
    if (n.has(s) && n.size > 1) n.delete(s); else n.add(s);
    return n;
  });
  const select = (sel) => { setSelection(sel); };

  if (!snap || !scene) {
    return <div className="twin"><div className="empty" style={{ paddingTop: 120 }}><b>Connexion au backend…</b>La topologie s'affichera dès la première mesure.</div></div>;
  }

  const common = { scene, proj, selection, onSelect: select, layers, sliceFilter, handovers, resetKey };
  const selected = selection && (selection.kind === "gnb" ? scene.gnbs.find((g) => g.id === selection.id)
    : selection.kind === "ue" ? scene.ues.find((u) => u.id === selection.id) : scene.core);

  const shift = selected ? (compact ? 282 : 324) : 0;
  return (
    <div className="twin" style={compact ? undefined : { height: "100%" }} data-view={view}>
      <div className="twin-stage" style={{ right: shift }}>
      {view === "3d" ? (
        <SceneBoundary onError={(e) => { setWhy2d(`La 3D n'a pas pu démarrer (${e?.message || "WebGL"}).`); setView("2d"); }}>
          <Suspense fallback={<div className="empty" style={{ paddingTop: 120 }}>Chargement de la scène 3D…</div>}>
            <TwinScene {...common} focus={focus} lowPower={lowPower} onLowPower={() => setLowPower(true)} cpu={snap.cpu_pct} />
          </Suspense>
        </SceneBoundary>
      ) : (
        <TwinMap2D {...common} />
      )}
      </div>

      <div className="twin-toolbar">
        <div className="float twin-mode" title={snap.mode === "real" ? "Mesures Open5GS / UERANSIM" : "Données produites par le simulateur du jumeau"}>
          <span className="dot" style={{ color: snap.mode === "real" ? "var(--ok)" : "var(--warn)" }} />
          {snap.mode === "real" ? snap.topology_label : "Démonstration · topologie simulée"}
        </div>
        <div className="float row tight" style={{ padding: 4 }}>
          {SLICES.map((s) => (
            <button key={s} className={`chip ${sliceFilter.has(s) ? "" : "off"}`} style={{ border: 0 }} onClick={() => toggleSlice(s)}
              aria-pressed={sliceFilter.has(s)} title={`Afficher / masquer ${s}`}>
              <span className="dot" style={{ color: SLICE_COLOR[s] }} />{s}
            </button>
          ))}
        </div>
        <div className="spacer" />
        {!compact && (
          <div className="float row tight" style={{ padding: 4 }}>
            {[["links", "Liens"], ["traffic", "Trafic"], ["labels", "Étiquettes"]].map(([k, l]) => (
              <button key={k} className={`chip ${layers[k] ? "" : "off"}`} style={{ border: 0 }} aria-pressed={layers[k]}
                onClick={() => setLayers((v) => ({ ...v, [k]: !v[k] }))}>{l}</button>
            ))}
          </div>
        )}
        <div className="float" style={{ padding: 3 }}>
          <Segmented size="sm" value={view} onChange={(v) => { if (v === "3d") setWhy2d(null); setView(v); }}
            options={[{ value: "3d", label: "3D" }, { value: "2d", label: "2D", title: "Vue isométrique légère (VM sans accélération 3D)" }]} />
        </div>
        <button className="btn sm icon float" title="Recentrer la vue" aria-label="Recentrer la vue" onClick={() => { setFocus(null); setResetKey((k) => k + 1); }}>
          <Icon name="target" size={15} />
        </button>
        {!compact && (
          <button className={`btn sm float ${scenario ? "primary" : ""}`} onClick={() => setScenario((v) => !v)}>
            <Icon name="sliders" size={15} />Scénario
          </button>
        )}
      </div>

      {((why2d && view === "2d") || (lowPower && view === "3d")) && (
        <div className="float xs muted" style={{ position: "absolute", top: 56, left: 12, padding: "6px 10px", zIndex: 4 }}>
          {why2d || "Rendu logiciel détecté : effets allégés."}
        </div>
      )}
      {snap.waiting_for_collector && (
        <div className="float small" style={{ position: "absolute", top: 56, left: "50%", transform: "translateX(-50%)", padding: "8px 14px", zIndex: 4 }}>
          Topologie du laboratoire affichée — en attente des mesures du collecteur.
        </div>
      )}

      <AnimatePresence>
        {scenario && !compact && <ScenarioPanel key="sc" real={snap.mode === "real"} onClose={() => setScenario(false)} />}
      </AnimatePresence>

      <AnimatePresence>
        {selected && (
          <motion.aside key={`${selection.kind}-${selection.id}`} className="inspector float" style={compact ? { top: 56, bottom: 56, width: 270 } : undefined}
            initial={{ opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 8 }} transition={{ duration: 0.2, ease: EASE }}>
            <Inspector sel={selection} item={selected} scene={scene} snap={snap} onSelect={select} navigate={navigate}
              onFocus={view === "3d" ? (p) => setFocus([...p]) : null} />
          </motion.aside>
        )}
      </AnimatePresence>

      <div className="twin-metrics float">
        <div><div className="k">UE actifs</div><div className="v">{stats.ue}</div></div>
        <div><div className="k">Latence moy.</div><div className="v">{fmt(stats.latency)} ms</div></div>
        <div><div className="k">Débit</div><div className="v">{fmt(stats.throughput, 0)} Mbps</div></div>
        <div><div className="k">Handovers / min</div><div className="v">{stats.handoversMin}</div></div>
        <div><div className="k">Alertes actives</div><div className="v" style={{ color: stats.alerts ? "var(--crit)" : undefined }}>{stats.alerts}</div></div>
      </div>
      {!compact && (
        <div className="twin-legend float">
          <span><span className="dot" style={{ color: "#7357E8" }} />Handover</span>
          <span><i style={{ width: 14, borderTop: "2px dashed #D97C06", display: "inline-block" }} />Handover prédit</span>
          <span><span className="ring" />Anomalie</span>
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ inspecteur
function Inspector({ sel, item, scene, snap, onSelect, navigate, onFocus }) {
  const close = <button className="btn sm icon ghost" aria-label="Fermer" onClick={() => onSelect(null)}><Icon name="x" size={15} /></button>;
  if (sel.kind === "core") {
    return (
      <>
        <div className="inspector-h"><Icon name="core" /><div style={{ flex: 1 }}><h4>{item.label}</h4><div className="xs muted">Cœur 5G {item.host ? `· ${item.host}` : ""}</div></div>{close}</div>
        <div className="inspector-b">
          <KV rows={[["CPU", `${fmt(snap.cpu_pct)} %`], ["Mémoire", `${fmt(snap.mem_pct)} %`], item.ip && ["Adresse", <span className="mono">{item.ip}</span>],
            item.upf_gateway && ["Passerelle UPF", <span className="mono">{item.upf_gateway}</span>], ["gNodeB connectés", scene.gnbs.length]]} />
          <div><div className="xs muted" style={{ marginBottom: 6 }}>Fonctions réseau</div>
            <div className="row tight">{(item.nfs || []).map((n) => <span key={n} className="tag neutral">{n}</span>)}</div></div>
          <button className="btn sm" onClick={() => navigate("/architecture")}><Icon name="layers" size={15} />Ouvrir l'architecture interne</button>
        </div>
      </>
    );
  }
  if (sel.kind === "gnb") {
    const ues = scene.ues.filter((u) => u.gnb === item.id);
    return (
      <>
        <div className="inspector-h"><Icon name="tower" /><div style={{ flex: 1 }}><h4>{gnbName(item.id)}</h4><div className="xs muted">{item.label}{item.ip ? ` · ${item.ip}` : ""}</div></div>{close}</div>
        <div className="inspector-b">
          <div className="row between"><StateTag state={item.state} />{onFocus && <button className="btn sm ghost" onClick={() => onFocus(item.pos)}>Centrer</button>}</div>
          <div>
            <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}><span className="small muted">Charge</span><b className="num">{pct(item.load)}</b></div>
            <Meter value={item.load} max={1} color={item.load > 0.85 ? "var(--warn)" : undefined} />
          </div>
          <KV rows={[["Débit servi", `${fmt(item.throughput, 0)} / ${fmt(item.capacity_mbps, 0)} Mbps`], ["Latence moy.", `${fmt(item.avg_latency)} ms`], ["Terminaux", item.n_ue]]} />
          <div className="row tight">{SLICES.map((s) => <SliceTag key={s} slice={s} count={item.slices?.[s] ?? 0} />)}</div>
          <NodeStateControl gnb={item} />
          <button className="btn sm" onClick={() => navigate(`/architecture?select=${encodeURIComponent(item.id)}&links=n2n3`)}>
            <Icon name="layers" size={15} />Connexions N2 / N3</button>
          {ues.length > 0 && (
            <div>
              <div className="xs muted" style={{ marginBottom: 4 }}>Terminaux attachés</div>
              <table className="table"><tbody>
                {ues.slice(0, 12).map((u) => (
                  <tr key={u.id} className="click" onClick={() => onSelect({ kind: "ue", id: u.id })}>
                    <td style={{ paddingLeft: 0 }}><span className="dot" style={{ color: SLICE_COLOR[u.slice], display: "inline-block", marginRight: 8 }} />{u.id}</td>
                    <td className="r" style={{ paddingRight: 0 }}>{fmt(u.latency)} ms</td>
                  </tr>
                ))}
              </tbody></table>
            </div>
          )}
        </div>
      </>
    );
  }
  const u = item;
  const pred = predictsHandover(u);
  return (
    <>
      <div className="inspector-h"><Icon name="device" /><div style={{ flex: 1 }}><h4>{u.id}</h4><div className="xs muted"><span className={`slice-dot-${u.slice}`}>●</span> {u.slice}</div></div>{close}</div>
      <div className="inspector-b">
        {u.alert && <div className={`tag ${u.alert === "critical" ? "crit" : "warn"}`} style={{ alignSelf: "flex-start" }}>Anomalie détectée · {u.alert_kind}</div>}
        <div>
          <div className="xs muted" style={{ marginBottom: 6 }}>Rattachement</div>
          <div className="row tight" style={{ fontSize: 13 }}>
            <button className="chip" onClick={() => onSelect({ kind: "gnb", id: u.gnb })}>{gnbName(u.gnb)}</button>
            {u.ho_target && u.ho_target !== u.gnb && (<><Icon name="arrow" size={14} color={pred ? "#D97C06" : "#98A2B3"} /><button className="chip" onClick={() => onSelect({ kind: "gnb", id: u.ho_target })}>{gnbName(u.ho_target)}</button></>)}
          </div>
          {u.ho_prob != null && (
            <div style={{ marginTop: 10 }}>
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                <span className="small muted">Probabilité de handover ≤ 5 s</span><b className="num">{pct(u.ho_prob)}</b>
              </div>
              <Meter value={u.ho_prob} max={1} color={pred ? "var(--warn)" : undefined} />
            </div>
          )}
        </div>
        <KV rows={[["Latence", `${fmt(u.latency)} ms`], ["Gigue", `${fmt(u.jitter, 2)} ms`], ["Débit", `${fmt(u.throughput, 2)} Mbps`], ["Pertes", `${fmt(u.loss, 2)} %`],
          ["RSRP", <span>{fmt(u.rsrp)} dBm{u.radio_kind === "estimated" && <span className="muted"> · estimé</span>}</span>],
          ["SINR", `${fmt(u.sinr)} dB`], u.speed != null && ["Vitesse", `${fmt(u.speed)} m/s`]]} />
        {u.injected && <div className="note">Démonstration : anomalie « {u.injected} » injectée dans le simulateur.</div>}
        {u.position_kind === "schematic" && <div className="note">Position schématique : UERANSIM ne fournit pas de localisation.</div>}
        <div className="row tight">
          <button className="btn sm" onClick={() => navigate(`/architecture?ue=${encodeURIComponent(u.id)}&flow=data`)}>
            <Icon name="layers" size={15} />Chemin dans l'architecture</button>
          <button className="btn sm" onClick={() => navigate(`/handover?ue=${encodeURIComponent(u.id)}`)}>Historique handover</button>
          {u.alert && <button className="btn sm" onClick={() => navigate(`/anomalies?ue=${encodeURIComponent(u.id)}`)}>Voir l'alerte</button>}
          {onFocus && <button className="btn sm ghost" onClick={() => onFocus(u.pos)}>Centrer</button>}
        </div>
      </div>
    </>
  );
}

function NodeStateControl({ gnb }) {
  const a = useAsync();
  const set = (state) => a.run(() => api.post(`/api/network/nodes/${encodeURIComponent(gnb.id)}/state`, { state }));
  return (
    <div>
      <div className="xs muted" style={{ marginBottom: 6 }}>État opérateur</div>
      <Segmented size="sm" value={gnb.state_override || "auto"} onChange={(v) => set(v)}
        options={[{ value: "auto", label: "Automatique" }, { value: "maintenance", label: STATE_LABEL.maintenance }]} />
      {a.error && <div className="xs" style={{ color: "var(--crit)", marginTop: 6 }}>{a.error}</div>}
    </div>
  );
}

// ------------------------------------------------------------------ scénario (mode démonstration)
function ScenarioPanel({ real, onClose }) {
  const [cfg, setCfg] = useState({ n_ue: 24, load_factor: 1, speed_factor: 1 });
  const [done, setDone] = useState(null);
  const a = useAsync();
  useEffect(() => { api.get("/api/settings").then((s) => s.live_config && setCfg(s.live_config)).catch(() => {}); }, []);
  const set = (k) => (e) => setCfg({ ...cfg, [k]: Number(e.target.value) });
  const apply = () => a.run(async () => { await api.post("/api/digital-twin/live-config", cfg); setDone("Scénario appliqué au jumeau."); });
  const inject = (kind) => a.run(async () => { const r = await api.post("/api/digital-twin/inject", { kind, duration: 40, n_ue: 3 }); setDone(`${kind} injecté sur ${r.ues.join(", ")}`); });
  return (
    <motion.div className="scenario float" initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} transition={{ duration: 0.18, ease: EASE }}>
      <div className="row"><b>Scénario</b><div className="spacer" /><button className="btn sm icon ghost" aria-label="Fermer" onClick={onClose}><Icon name="x" size={15} /></button></div>
      {real && <div className="note">Réseau réel : ces réglages ne changent que le simulateur, pas Open5GS.</div>}
      <label className="field">Terminaux · {cfg.n_ue}<input type="range" min="3" max="80" value={cfg.n_ue} onChange={set("n_ue")} /></label>
      <label className="field">Charge · ×{cfg.load_factor}<input type="range" min="0.3" max="3" step="0.1" value={cfg.load_factor} onChange={set("load_factor")} /></label>
      <label className="field">Vitesse · ×{cfg.speed_factor}<input type="range" min="0" max="4" step="0.1" value={cfg.speed_factor} onChange={set("speed_factor")} /></label>
      <Button variant="primary" onClick={apply} disabled={a.busy}>Appliquer</Button>
      <div className="xs muted">Injecter une anomalie (40 s)</div>
      <div className="row tight">
        {[["ddos_flood", "DDoS"], ["latency_spike", "Pic de latence"], ["packet_loss_burst", "Pertes"], ["signal_drop", "Perte de signal"], ["upf_overload", "UPF saturé"]].map(([k, l]) => (
          <button key={k} className="chip" onClick={() => inject(k)} disabled={a.busy || real}>{l}</button>
        ))}
      </div>
      {(done || a.error) && <div className="xs" style={{ color: a.error ? "var(--crit)" : "var(--ok)" }}>{a.error || done}</div>}
    </motion.div>
  );
}
