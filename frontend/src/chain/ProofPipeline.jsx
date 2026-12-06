import { motion } from "framer-motion";
import { Icon } from "../components/Icon";
import { Term } from "../components/Glossary";
import { useBeginner } from "../lib/mode";
import { time } from "../lib/format";
import { EASE } from "../components/ui";

export const VERDICT = {
  "INTÈGRE": "ok", "FALSIFICATION DÉTECTÉE": "crit", "FABRIC INDISPONIBLE": "neutral", "TRANSACTION EN ATTENTE": "warn",
};
const NODES = [
  { key: "event", icon: "sparkle", title: "Événement 5G", hint: "Ce qui s'est passé dans le réseau" },
  { key: "hash", icon: "lock", title: "SHA-256", hint: "Empreinte unique du contenu", term: "sha256" },
  { key: "tx", icon: "link", title: "Transaction", hint: "Envoi de l'empreinte au registre", term: "endorsement" },
  { key: "block", icon: "blockchain", title: "Bloc", hint: "Empreinte scellée et chaînée" },
  { key: "verify", icon: "refresh", title: "Vérification", hint: "Recalcul et comparaison" },
  { key: "result", icon: "shieldcheck", title: "Résultat", hint: "Intègre ou falsifié" },
];
const short = (h, n = 8) => (h ? `${String(h).slice(0, n)}…${String(h).slice(-4)}` : "—");

function nodeState(key, steps, verif, progress, i) {
  if (!verif) return i === 0 ? "now" : "idle";
  if (i > progress) return "idle";
  const s = steps.find((x) => x.key === key);
  if (key === "tx") {
    if (s.state === "pending") return "warn";
    if (s.state === "unavailable") return "off";
    if (s.state === "mismatch") return "bad";
  }
  if (key === "result") return VERDICT[verif.verdict] === "ok" ? "ok" : VERDICT[verif.verdict] === "crit" ? "bad" : VERDICT[verif.verdict] === "warn" ? "warn" : "off";
  return s?.ok ? "ok" : "bad";
}

function value(key, detail, verif, labelOf) {
  const s = verif?.steps?.find((x) => x.key === key);
  switch (key) {
    case "event": return detail ? <><b>{labelOf ? labelOf(detail.event_type) : detail.event_type}</b><span>{time(detail.ts)} · {detail.source}</span></> : "—";
    case "hash": return <span className="mono">{short(s?.value || detail?.payload_hash)}</span>;
    case "tx": {
      if (!verif) return <span>{detail?.fabric ? `Fabric : ${detail.fabric.status}` : "chaîne locale"}</span>;
      if (s.state === "ok" || s.state === "mismatch") return <span className="mono">{short(s.value, 10)}</span>;
      if (s.state === "pending") return <span>Fabric : en attente</span>;
      if (s.state === "unavailable") return <span>Fabric indisponible</span>;
      return <span>{s.state === "not_anchored" ? "chaîne locale (type non ancré)" : "chaîne locale"}</span>;
    }
    case "block": return <span>#{detail?.block_height ?? "—"}{s?.fabric_height ? ` · canal ${s.fabric_height}` : ""}</span>;
    case "verify": return s ? <span className="mono">{short(s.recomputed, 6)} {s.ok ? "=" : "≠"} {short(s.onchain, 6)}</span> : "—";
    case "result": return verif ? <b>{verif.verdict}</b> : "—";
    default: return null;
  }
}

/** Pipeline pédagogique : la vérification parcourt les 6 étapes (une par 280 ms). */
export default function ProofPipeline({ detail, verif, progress, labelOf }) {
  const beginner = useBeginner();
  const steps = verif?.steps || [];
  const pct = verif ? Math.min(100, (100 * progress) / (NODES.length - 1)) : 0;
  return (
    <div className="pipeline">
      <div className="pipe-track"><motion.i style={{ width: `${pct}%` }} animate={{ width: `${pct}%` }} transition={{ duration: 0.26, ease: EASE }} />
        {verif && progress < NODES.length - 1 && <motion.b style={{ left: `${pct}%` }} animate={{ left: `${pct}%` }} transition={{ duration: 0.26, ease: EASE }} />}
      </div>
      {NODES.map((n, i) => {
        const st = nodeState(n.key, steps, verif, progress, i);
        return (
          <div key={n.key} className={`pipe-node ${st}`}>
            <div className="pipe-ic"><Icon name={st === "bad" ? "x" : st === "ok" && n.key === "result" ? "check" : n.icon} size={18} /></div>
            <div className="pipe-t">{n.term ? <Term k={n.term}>{n.title}</Term> : n.title}</div>
            {beginner && <div className="pipe-hint">{n.hint}</div>}
            <div className="pipe-v">{(verif ? i <= progress : i === 0) ? value(n.key, detail, verif, labelOf) : <span className="muted">·</span>}</div>
          </div>
        );
      })}
    </div>
  );
}
