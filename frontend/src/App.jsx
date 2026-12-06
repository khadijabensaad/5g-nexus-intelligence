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
import Security from "./pages/Security";
import Architecture from "./pages/Architecture";
import IntegrationLab from "./pages/IntegrationLab";
import Infra from "./pages/Infra";
import { useGlossary } from "./components/Glossary";
import { useMode } from "./lib/mode";

export const NAV = [
  { group: "Supervision", items: [
    { to: "/", label: "Vue d'ensemble", q: "Quel est l'état du réseau ?", icon: "overview", el: Overview,
      goal: "Voir en un coup d'œil si le réseau va bien.", def: "Indicateurs clés, jumeau compact et derniers événements." },
    { to: "/twin", label: "Jumeau numérique", q: "Comment le réseau est-il organisé ?", icon: "twin", el: TwinPage, full: true,
      goal: "Observer antennes, terminaux, slices et mobilité.", def: "Un jumeau numérique est une copie virtuelle du réseau, mise à jour en continu." },
    { to: "/architecture", label: "Architecture 5G", q: "Comment le cœur 5G fonctionne-t-il ?", icon: "cube", el: Architecture, full: true,
      goal: "Comprendre chaque fonction du réseau 5G et ses échanges.", def: "Architecture SA : terminaux, antennes, plan de contrôle, plan utilisateur, Internet." },
    { to: "/data", label: "Données", q: "Comment évoluent les mesures ?", icon: "data", el: DataExplorer,
      goal: "Explorer et exporter les mesures.", def: "Chaque ligne est une mesure d'un terminal à un instant donné." },
  ] },
  { group: "Intelligence", items: [
    { to: "/handover", label: "Handover", q: "Quel terminal va changer d'antenne ?", icon: "handover", el: Handover,
      goal: "Anticiper les changements d'antenne.", def: "Un handover est le passage d'un terminal d'une antenne à une autre." },
    { to: "/anomalies", label: "Anomalies", q: "Que faut-il surveiller ?", icon: "anomaly", el: Anomalies, badge: true,
      goal: "Repérer les comportements inhabituels.", def: "Une anomalie est une mesure atypique ; ce n'est pas forcément une attaque." },
    { to: "/optimizer", label: "Optimisation", q: "Comment répartir les ressources ?", icon: "optimizer", el: Optimizer,
      goal: "Répartir la capacité entre les slices.", def: "Une slice est un réseau virtuel dédié à un usage (vidéo, véhicules, capteurs)." },
    { to: "/generative", label: "IA générative", q: "Quelles données puis-je générer ?", icon: "generative", el: Generative,
      goal: "Créer des données réalistes pour tester.", def: "Les données générées imitent les vraies mesures sans les copier." },
  ] },
  { group: "Laboratoires", items: [
    { to: "/security", label: "Security Center", q: "Le réseau résiste-t-il aux attaques ?", icon: "shieldcheck", el: Security,
      goal: "Tester des attaques contrôlées et les protections.", def: "Détecter n'est pas protéger : l'IA alerte, le firewall et les ACL bloquent." },
    { to: "/blockchain", label: "Blockchain", q: "Les événements sont-ils infalsifiables ?", icon: "blockchain", el: Blockchain,
      goal: "Prouver qu'un événement n'a pas été modifié.", def: "Seule l'empreinte de l'événement est inscrite dans un registre partagé." },
    { to: "/integration", label: "Integration Lab", q: "Toutes les briques fonctionnent-elles ensemble ?", icon: "timeline", el: IntegrationLab,
      goal: "Dérouler un scénario complet, de l'UE à la blockchain.", def: "15 étapes ; chacune indique si elle est réelle, issue du jumeau ou simulée." },
    { to: "/infra", label: "Déploiement", q: "Où tourne chaque composant ?", icon: "server", el: Infra,
      goal: "Distinguer l'application, le réseau 5G et les conteneurs.", def: "Edge : traiter les données près des antennes pour répondre plus vite." },
    { to: "/quantum", label: "Quantique", q: "Quelle allocation est optimale ?", icon: "quantum", el: QuantumLab,
      goal: "Comparer optimisation classique et quantique.", def: "Le QAOA est simulé sur processeur classique." },
  ] },
];
const SETTINGS = { to: "/settings", label: "Paramètres", q: "Sources, modèles et connexions", icon: "settings", el: Settings,
  goal: "Choisir la source de données et gérer les modèles.", def: "Démonstration = jumeau simulé ; réseau réel = mesures du collecteur." };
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

function ModeSwitch() {
  const { mode, setMode } = useMode();
  return (
    <div className="seg sm" role="tablist" aria-label="Niveau d'explication">
      {[["beginner", "Débutant"], ["technical", "Technique"]].map(([v, l]) => (
        <button key={v} role="tab" aria-selected={mode === v} className={mode === v ? "on" : ""} onClick={() => setMode(v)}>{l}</button>
      ))}
    </div>
  );
}

function Intro({ item }) {
  const { mode } = useMode();
  if (mode !== "beginner" || !item.goal) return null;
  return (
    <div className="intro">
      <Icon name="info" size={15} />
      <span><b>Objectif</b> {item.goal}</span>
      <span className="muted">{item.def}</span>
    </div>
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
  const gloss = useGlossary();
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
            <div className="right">
              <ModeSwitch />
              <button className="btn sm ghost" onClick={() => gloss.open()} title="Dictionnaire des métriques"><Icon name="book" size={15} /><span className="hide-sm">Dictionnaire</span></button>
              <LiveState /><SourcePill />
            </div>
          </header>
          <Intro item={cur} />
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
