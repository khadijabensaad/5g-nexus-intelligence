import { BANDS, PLANE_COLOR, STATUS } from "./model";

/*  Vue 2D de l'architecture SA (SVG) : repli sans WebGL, et vue la plus lisible pour un schéma.
    Le plan de contrôle est au-dessus, le plan utilisateur en dessous, comme dans les schémas 3GPP. */
const reduce = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
const NW = 104, NH = 44;

function edgePath(a, b) {
  const [x1, y1] = a.pos2, [x2, y2] = b.pos2;
  if (Math.abs(y1 - y2) < 4 || Math.abs(x1 - x2) < 4) return `M${x1} ${y1} L${x2} ${y2}`;
  const mx = (x1 + x2) / 2;
  return `M${x1} ${y1} C${mx} ${y1} ${mx} ${y2} ${x2} ${y2}`;
}
function arc(a, b) {
  const [x1, y1] = a.pos2, [x2, y2] = b.pos2;
  const mx = (x1 + x2) / 2, my = Math.min(y1, y2) - 40 - Math.abs(x1 - x2) * 0.08;
  return `M${x1} ${y1 - NH / 2} Q${mx} ${my} ${x2} ${y2 - NH / 2}`;
}

export default function ArchMap2D({ data, hl, hidden, selected, onSelect, step, resolve }) {
  const host = { cp: data.lab?.core && `VM1 · ${data.lab.core}`, up: data.lab?.core && `VM1 · ${data.lab.core}`,
    ran: data.lab?.ran?.[0] && `VM2 · ${data.lab.ran[0]}` };
  const byId = Object.fromEntries(data.nodes.map((n) => [n.id, n]));
  const visible = (n) => !hidden.has(n.layer);
  const dim = (id) => hl && !hl.has(id);
  const sbiNodes = data.sbi.map((id) => byId[id]).filter(Boolean);
  const from = step && byId[resolve(step.from)], to = step && byId[resolve(step.to)];
  const flowD = from && to ? arc(from, to) : null;

  return (
    <svg className="arch2d" viewBox="0 0 1000 620" role="img" aria-label="Architecture 5G SA du laboratoire"
      onClick={() => onSelect(null)}>
      {BANDS.filter((b) => !hidden.has(b.key)).map((b) => (
        <g key={b.key}>
          <rect x={b.x} y={b.y} width={b.w} height={b.h} rx="14" className={`band band-${b.key}`} />
          <text x={b.x + 12} y={b.y + 20} className="band-t">{b.label}</text>
          {host[b.key] && b.key !== "ran" && <text x={b.x + b.w - 12} y={b.y + 20} textAnchor="end" className="node-s">{host[b.key]}</text>}
          {host[b.key] && b.key === "ran" && <text x={b.x + 12} y={b.y + b.h - 10} className="node-s">{host[b.key]}</text>}
        </g>
      ))}

      {!hidden.has("cp") && (
        <g opacity={hl && !sbiNodes.some((n) => hl.has(n.id)) ? 0.25 : 1}>
          <line x1="360" y1="150" x2="900" y2="150" stroke="#7357E8" strokeWidth="2.5" strokeLinecap="round" />
          <text x="908" y="154" className="iface" fill="#7357E8">SBI</text>
          {sbiNodes.map((n) => <line key={n.id} x1={n.pos2[0]} y1={n.pos2[1] + (n.pos2[1] < 150 ? NH / 2 : -NH / 2)} x2={n.pos2[0]} y2="150" stroke="#B9AAF5" strokeWidth="1.5" />)}
        </g>
      )}

      {data.edges.map((e) => {
        const a = byId[e.from], b = byId[e.to];
        if (!a || !b || !visible(a) || !visible(b)) return null;
        const on = hl && hl.has(e.from) && hl.has(e.to);
        const [lx, ly] = [(a.pos2[0] + b.pos2[0]) / 2, (a.pos2[1] + b.pos2[1]) / 2];
        return (
          <g key={e.id} opacity={hl && !on ? 0.18 : 1}>
            <path d={edgePath(a, b)} fill="none" stroke={on ? PLANE_COLOR[e.plane] : "#CFD6E0"} strokeWidth={on ? 2.4 : 1.6}
              strokeDasharray={e.plane === "edge" || e.plane === "extra" ? "5 5" : "0"} />
            {e.iface && e.plane !== "radio" && <text x={lx} y={ly - 6} textAnchor="middle" className="iface">{e.iface}</text>}
          </g>
        );
      })}

      {data.nodes.filter(visible).map((n) => {
        const st = STATUS[n.status] || STATUS.declared;
        const [x, y] = n.pos2;
        const isUe = n.type === "ue";
        const w = isUe ? 92 : NW;
        return (
          <g key={n.id} className={`anode ${selected === n.id ? "sel" : ""}`} opacity={dim(n.id) ? 0.25 : 1}
            onClick={(ev) => { ev.stopPropagation(); onSelect(n.id); }} tabIndex={0} role="button" aria-label={`${n.label} : ${st.label}`}
            onKeyDown={(ev) => ev.key === "Enter" && onSelect(n.id)}>
            <rect x={x - w / 2} y={y - NH / 2} width={w} height={NH} rx="10" fill="#fff"
              stroke={selected === n.id ? "#2456D8" : st.dash ? "#CFD6E0" : "#B8C2D1"} strokeWidth={selected === n.id ? 2 : 1.2}
              strokeDasharray={st.dash ? "4 4" : "0"} />
            <circle cx={x - w / 2 + 13} cy={y} r="4.5" fill={st.color} />
            <text x={x - w / 2 + 24} y={y + 4.5} className="node-t" fill={st.dash ? "#6A768B" : "#0F1B33"}>{n.label}</text>
          </g>
        );
      })}
      {data.more_ues > 0 && !hidden.has("users") && <text x="128" y="310" textAnchor="end" className="node-s">+{data.more_ues}</text>}

      {flowD && (
        <g pointerEvents="none">
          <path d={flowD} fill="none" stroke="#2456D8" strokeWidth="2.5" strokeDasharray="6 5" className="flow-dash" />
          {!reduce && (
            <circle r="6" fill="#2456D8">
              <animateMotion key={flowD} dur="1.3s" repeatCount="indefinite" path={flowD} />
            </circle>
          )}
        </g>
      )}
    </svg>
  );
}
