import { useEffect, useState } from "react";
import { AnimatePresence, motion, MotionConfig } from "framer-motion";
import { Icon } from "./components/Icon";
import { EASE } from "./components/ui";
import { useRouter } from "./lib/router";
import { useLive, usePoll } from "./lib/live";
import { api } from "./lib/api";
import Overview from "./pages/Overview";
import TwinPage from "./pages/TwinPage";
import DataExplorer from "./pages/DataExplorer";
import Handover from "./pages/Handover";
import Anomalies from "./pages/Anomalies";
import Optimizer from "./pages/Optimizer";
import Generative from "./pages/Generative";
import Blockchain from "./pages/Blockchain";
import QuantumLab from "./pages/QuantumLab";
import Settings from "./pages/Settings";

export const NAV = [
  { group: "Supervision", items: [
    { to: "/", label: "Vue d'ensemble", q: "Quel est l'état du réseau ?", icon: "overview", el: Overview },
    { to: "/twin", label: "Jumeau numérique", q: "Comment le réseau est-il organisé ?", icon: "twin", el: TwinPage, full: true },
    { to: "/data", label: "Données", q: "Comment évoluent les mesures ?", icon: "data", el: DataExplorer },
  ] },
  { group: "Intelligence", items: [
    { to: "/handover", label: "Handover", q: "Quel terminal va changer d'antenne ?", icon: "handover", el: Handover },
    { to: "/anomalies", label: "Anomalies", q: "Que faut-il surveiller ?", icon: "anomaly", el: Anomalies, badge: true },
    { to: "/optimizer", label: "Optimisation", q: "Comment répartir les ressources ?", icon: "optimizer", el: Optimizer },
    { to: "/generative", label: "IA générative", q: "Quelles données puis-je générer ?", icon: "generative", el: Generative },
  ] },
  { group: "Laboratoires", items: [
    { to: "/blockchain", label: "Blockchain", q: "Quels événements sont enregistrés ?", icon: "blockchain", el: Blockchain },
    { to: "/quantum", label: "Quantique", q: "Quelle allocation est optimale ?", icon: "quantum", el: QuantumLab },
  ] },
];
const SETTINGS = { to: "/settings", label: "Paramètres", q: "Sources, modèles et connexions", icon: "settings", el: Settings };
const ALL = [...NAV.flatMap((g) => g.items), SETTINGS];

function SourcePill() {
  const { snap } = useLive();
  const { navigate } = useRouter();
  if (!snap) return null;
  const real = snap.mode === "real";
  return (
    <button className={`source-pill ${real ? "real" : "demo"}`} onClick={() => navigate("/settings")}
      title={real ? "Mesures du réseau Open5GS / UERANSIM" : "Données simulées par le jumeau numérique (démonstration)"}>
      <span className="dot" />{real ? "Réseau réel" : "Démonstration"}
      {snap.waiting_for_collector && <span className="muted">· en attente du collecteur</span>}
    </button>
  );
}

function LiveState() {
  const { transport } = useLive();
  const label = { websocket: "Temps réel", polling: "Actualisation 1,5 s", offline: "Backend injoignable", connecting: "Connexion…" }[transport];
  return (
    <span className="row tight small muted" title={transport === "websocket" ? "WebSocket /ws/live connecté" : "WebSocket indisponible : polling HTTP"}>
      <span className={`live-dot ${transport === "offline" || transport === "connecting" ? "off" : ""}`} /><span className="live-label">{label}</span>
    </span>
  );
}

export default function App() {
  const { path, navigate } = useRouter();
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("nx.side") === "1");
  const [mobileOpen, setMobileOpen] = useState(false);
  useEffect(() => { try { localStorage.setItem("nx.side", collapsed ? "1" : "0"); } catch { /* stockage indisponible */ } }, [collapsed]);
  const { data: sum } = usePoll(() => api.get("/api/anomalies/summary"), 8000);
  const openCrit = (sum?.by_risk || []).find((r) => r.risk === "critical")?.n || 0;
  const cur = ALL.find((n) => n.to === path) || ALL[0];
  const Page = cur.el;

  const item = (n) => (
    <button key={n.to} className={`nav-item ${n.to === cur.to ? "active" : ""}`} onClick={() => { navigate(n.to); setMobileOpen(false); }}
      title={collapsed ? n.label : undefined} aria-current={n.to === cur.to ? "page" : undefined}>
      <Icon name={n.icon} />
      <span className="nav-label">{n.label}</span>
      {n.badge && openCrit > 0 && <span className="nav-badge num">{openCrit > 99 ? "99+" : openCrit}</span>}
    </button>
  );

  return (
    <MotionConfig reducedMotion="user">
      <div className={`shell ${collapsed ? "collapsed" : ""} ${mobileOpen ? "mobile-open" : ""}`}>
        {mobileOpen && <div className="side-scrim" onClick={() => setMobileOpen(false)} />}
        <aside className="side" aria-label="Navigation">
          <div className="brand">
            <div className="brand-mark">
              <svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="#fff" strokeWidth="2" strokeLinejoin="round"><path d="M4 15l6-10 6 10" /><circle cx="10" cy="15" r="1.8" fill="#5B8CFF" stroke="none" /></svg>
            </div>
            <div className="brand-text"><b>5G Nexus</b><span>Network intelligence</span></div>
          </div>
          {NAV.map((g) => (
            <div key={g.group} className="nav-group">
              <div className="nav-group-title">{g.group}</div>
              {g.items.map(item)}
            </div>
          ))}
          <div className="side-foot">
            {item(SETTINGS)}
            <button className="nav-item" onClick={() => setCollapsed(!collapsed)} aria-label={collapsed ? "Déplier le menu" : "Replier le menu"}>
              <Icon name={collapsed ? "expand" : "collapse"} /><span className="nav-label">Replier</span>
            </button>
          </div>
        </aside>
        <div className="main">
          <header className="topbar">
            <button className="btn sm icon ghost menu-btn" aria-label="Ouvrir le menu" onClick={() => setMobileOpen(true)}><Icon name="menu" size={16} /></button>
            <h1>{cur.label}</h1>
            <span className="q">{cur.q}</span>
            <div className="right"><LiveState /><SourcePill /></div>
          </header>
          <AnimatePresence mode="wait" initial={false}>
            <motion.main key={cur.to} className={cur.full ? "page-full" : "page"}
              initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
              transition={{ duration: 0.16, ease: EASE }}>
              <Page />
            </motion.main>
          </AnimatePresence>
        </div>
      </div>
    </MotionConfig>
  );
}
