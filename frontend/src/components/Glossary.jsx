import { createContext, useContext, useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Icon } from "./Icon";
import { EASE } from "./ui";
import { GLOSSARY, GLOSSARY_BY_KEY } from "../lib/glossary";
import { useBeginner } from "../lib/mode";

const Ctx = createContext({ open: () => {} });
export const useGlossary = () => useContext(Ctx);

export function GlossaryProvider({ children }) {
  const [state, setState] = useState({ open: false, k: null });
  const value = useMemo(() => ({ open: (k = null) => setState({ open: true, k }) }), []);
  return (
    <Ctx.Provider value={value}>
      {children}
      <GlossaryDrawer open={state.open} focus={state.k} onClose={() => setState({ open: false, k: null })} />
    </Ctx.Provider>
  );
}

/** Terme cliquable : ouvre le dictionnaire sur sa définition. */
export function Term({ k, children }) {
  const { open } = useGlossary();
  const g = GLOSSARY_BY_KEY[k];
  return (
    <button type="button" className="term" onClick={(e) => { e.stopPropagation(); open(k); }}
      title={g ? g.simple : undefined}>{children || g?.name}</button>
  );
}

function GlossaryDrawer({ open, focus, onClose }) {
  const beginner = useBeginner();
  const [q, setQ] = useState("");
  const listRef = useRef(null);
  useEffect(() => { if (open) setQ(""); }, [open]);
  useEffect(() => {
    if (!open || !focus) return;
    const t = setTimeout(() => listRef.current?.querySelector(`[data-k="${focus}"]`)?.scrollIntoView({ block: "center" }), 60);
    return () => clearTimeout(t);
  }, [open, focus]);
  useEffect(() => {
    const on = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", on);
    return () => window.removeEventListener("keydown", on);
  }, [onClose]);
  const items = GLOSSARY.filter((g) => !q || (g.name + g.simple + g.tech).toLowerCase().includes(q.toLowerCase()));
  const groups = [...new Set(items.map((g) => g.group))];
  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div className="drawer-bg" onClick={onClose} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} />
          <motion.aside className="drawer" role="dialog" aria-label="Dictionnaire des métriques"
            initial={{ x: 24, opacity: 0 }} animate={{ x: 0, opacity: 1 }} exit={{ x: 24, opacity: 0 }} transition={{ duration: 0.22, ease: EASE }}>
            <div className="drawer-h">
              <Icon name="book" /><h3 style={{ flex: 1 }}>Dictionnaire</h3>
              <button className="btn sm icon ghost" aria-label="Fermer" onClick={onClose}><Icon name="x" size={15} /></button>
            </div>
            <div style={{ padding: "0 16px 10px" }}>
              <input className="input" placeholder="Rechercher une métrique…" value={q} onChange={(e) => setQ(e.target.value)} autoFocus />
            </div>
            <div className="drawer-b" ref={listRef}>
              {groups.map((grp) => (
                <div key={grp}>
                  <div className="nav-group-title" style={{ padding: "12px 0 6px" }}>{grp}</div>
                  {items.filter((g) => g.group === grp).map((g) => (
                    <div key={g.k} data-k={g.k} className={`gloss ${focus === g.k ? "on" : ""}`}>
                      <div className="row between"><b>{g.name}</b>{g.unit && <span className="tag neutral">{g.unit}</span>}</div>
                      <p>{beginner ? g.simple : g.tech}</p>
                      {!beginner && <p className="muted">{g.simple}</p>}
                      {g.ref && <div className="xs"><span className="muted">Référence · </span>{g.ref}</div>}
                      {beginner && g.ex && <div className="xs muted" style={{ marginTop: 4 }}>{g.ex}</div>}
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}
