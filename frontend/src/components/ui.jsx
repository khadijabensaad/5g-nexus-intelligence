import { AnimatePresence, motion } from "framer-motion";
import { Icon } from "./Icon";
import { SLICE_COLOR, SLICE_HINT, STATE_COLOR, STATE_LABEL } from "../lib/format";

export const EASE = [0.23, 1, 0.32, 1];

export function Panel({ title, sub, actions, children, flush, className = "", style }) {
  return (
    <section className={`panel ${className}`} style={style}>
      {(title || actions) && (
        <div className="panel-h">
          <div>
            {title && <h3>{title}</h3>}
            {sub && <div className="sub">{sub}</div>}
          </div>
          <div className="spacer" />
          {actions}
        </div>
      )}
      <div className={`panel-b ${flush ? "flush" : ""}`}>{children}</div>
    </section>
  );
}

export function Stats({ items }) {
  return (
    <div className="stats">
      {items.map((s) => (
        <div key={s.label} className={`stat ${s.tone || ""}`}>
          <div className="label">{s.label}{s.hint && <Hint text={s.hint} />}</div>
          <div className="value">{s.value}{s.unit && <span className="unit">{s.unit}</span>}</div>
          {s.foot && <div className="foot">{s.foot}</div>}
        </div>
      ))}
    </div>
  );
}

export function Button({ variant = "", size = "", icon, children, ...rest }) {
  return (
    <button className={`btn ${variant} ${size} ${!children && icon ? "icon" : ""}`} {...rest}>
      {icon && <Icon name={icon} size={size === "sm" ? 15 : 16} />}
      {children}
    </button>
  );
}

export function Segmented({ value, options, onChange, size = "" }) {
  return (
    <div className={`seg ${size}`} role="tablist">
      {options.map((o) => (
        <button key={o.value} role="tab" aria-selected={o.value === value} className={o.value === value ? "on" : ""}
          onClick={() => onChange(o.value)} title={o.title}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function SliceTag({ slice, count }) {
  return (
    <span className="chip" title={SLICE_HINT[slice]}>
      <span className="dot" style={{ color: SLICE_COLOR[slice] }} />{slice}{count !== undefined && <b>{count}</b>}
    </span>
  );
}

export function StateTag({ state }) {
  const tone = { normal: "ok", congestion: "warn", anomaly: "crit", maintenance: "neutral" }[state] || "neutral";
  return <span className={`tag ${tone}`}><span className="dot" style={{ color: STATE_COLOR[state] }} />{STATE_LABEL[state] || state}</span>;
}

export function RiskTag({ risk }) {
  return <span className={`tag ${risk === "critical" ? "crit" : "warn"}`}>{risk === "critical" ? "Critique" : "Avertissement"}</span>;
}

export function Hint({ text }) {
  return (
    <span className="hint" tabIndex={0} aria-label={text}>
      <Icon name="info" size={14} />
      <span className="tip" role="tooltip">{text}</span>
    </span>
  );
}

export function Meter({ value, max = 1, color, label }) {
  const w = Math.max(0, Math.min(100, (100 * (value || 0)) / max));
  return (
    <div className="meter" role="meter" aria-valuenow={value} aria-valuemax={max} aria-label={label}>
      <i style={{ width: `${w}%`, background: color }} />
    </div>
  );
}

export function More({ label = "Détails", children, open }) {
  return (
    <details className="more" open={open}>
      <summary><Icon name="chevron" size={14} />{label}</summary>
      <div style={{ paddingTop: 10 }}>{children}</div>
    </details>
  );
}

export function Empty({ title, children, action }) {
  return (
    <div className="empty">
      {title && <b>{title}</b>}
      <div>{children}</div>
      {action && <div style={{ marginTop: 14 }}>{action}</div>}
    </div>
  );
}

export function ErrorNote({ error }) {
  if (!error) return null;
  return <div className="error" role="alert">{error}</div>;
}

export function Modal({ open, title, children, onClose, actions }) {
  return (
    <AnimatePresence>
      {open && (
        <motion.div className="modal-bg" onClick={onClose}
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.15 }}>
          <motion.div className="modal" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}
            initial={{ opacity: 0, scale: 0.97, y: 6 }} animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.98 }} transition={{ duration: 0.2, ease: EASE }}>
            <h3>{title}</h3>
            <div style={{ marginBottom: 18 }}>{children}</div>
            <div className="row" style={{ justifyContent: "flex-end" }}>{actions}</div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

export function Tabs({ value, tabs, onChange }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((t) => (
        <button key={t.value} role="tab" aria-selected={value === t.value} className={value === t.value ? "on" : ""} onClick={() => onChange(t.value)}>
          {t.label}
        </button>
      ))}
    </div>
  );
}

export function KV({ rows }) {
  return (
    <dl className="kv">
      {rows.filter(Boolean).map(([k, v]) => (
        <div key={k} style={{ display: "contents" }}><dt>{k}</dt><dd>{v}</dd></div>
      ))}
    </dl>
  );
}
