import { useEffect, useMemo, useRef, useState } from "react";
import { SLICE_COLOR, STATE_COLOR, gnbName } from "../lib/format";
import { HEX_R, hexGrid, highlightSet, predictsHandover, tileShading } from "./model";

/*  Vue isométrique 2D (SVG) du même modèle : utilisée quand WebGL est indisponible (VM sans
    accélération 3D) ou à la demande. Mêmes données, mêmes interactions que la scène 3D. */

const K = 22;                                   // pixels par unité de scène
const iso = (x, z, h = 0) => [(x - z) * 0.866 * K, (x + z) * 0.5 * K - h * K];
const HEX_PTS = [0, 1, 2, 3, 4, 5].map((k) => [Math.sin((k * Math.PI) / 3) * HEX_R * 0.93, Math.cos((k * Math.PI) / 3) * HEX_R * 0.93]);
const rgb = (c, i) => `rgb(${Math.round(c[i * 3] * 255)},${Math.round(c[i * 3 + 1] * 255)},${Math.round(c[i * 3 + 2] * 255)})`;
const ANT = 2.45;

export default function TwinMap2D({ scene, proj, selection, onSelect, layers, sliceFilter, handovers, resetKey }) {
  const tiles = useMemo(() => hexGrid(proj.width, proj.depth), [proj.width, proj.depth]);
  const selGnb = selection?.kind === "gnb" ? selection.id : null;
  const shadingKey = scene.gnbs.map((g) => `${g.id}:${g.state}:${Math.round((g.load || 0) * 20)}`).join("|") + selGnb;
  const shading = useMemo(() => tileShading(tiles, scene.gnbs, proj.coverage, selGnb), [tiles, shadingKey]); // eslint-disable-line
  const hl = useMemo(() => highlightSet(scene, selection), [scene, selection]);
  const ues = scene.ues.filter((u) => sliceFilter.has(u.slice));
  const gp = Object.fromEntries(scene.gnbs.map((g) => [g.id, g.pos]));

  // cadrage : boîte englobante des tuiles projetées
  const box = useMemo(() => {
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    tiles.forEach(([x, z]) => { const [a, b] = iso(x, z); x0 = Math.min(x0, a); x1 = Math.max(x1, a); y0 = Math.min(y0, b); y1 = Math.max(y1, b); });
    // léger recadrage : la zone simulée déborde un peu, le réseau occupe ainsi l'essentiel de la vue
    const w = (x1 - x0) * 0.86, h = (y1 - y0 + 120) * 0.86;
    return { x: (x0 + x1) / 2 - w / 2, y: (y0 + y1) / 2 - 40 - h / 2, w, h };
  }, [tiles]);
  const [vb, setVb] = useState(box);
  useEffect(() => setVb(box), [box, resetKey]);
  const drag = useRef(null);
  const svgRef = useRef(null);

  const onWheel = (e) => {
    const r = svgRef.current.getBoundingClientRect();
    const fx = (e.clientX - r.left) / r.width, fy = (e.clientY - r.top) / r.height;
    const k = e.deltaY > 0 ? 1.12 : 1 / 1.12;
    setVb((v) => {
      const w = Math.min(box.w * 2, Math.max(box.w * 0.25, v.w * k)), h = (w / v.w) * v.h;
      return { x: v.x + (v.w - w) * fx, y: v.y + (v.h - h) * fy, w, h };
    });
  };
  const onDown = (e) => { drag.current = { x: e.clientX, y: e.clientY, vb }; };
  const onMove = (e) => {
    if (!drag.current) return;
    const r = svgRef.current.getBoundingClientRect();
    const d = drag.current;
    setVb({ ...d.vb, x: d.vb.x - ((e.clientX - d.x) * d.vb.w) / r.width, y: d.vb.y - ((e.clientY - d.y) * d.vb.h) / r.height });
  };
  const onUp = (e) => {
    const d = drag.current;
    drag.current = null;
    if (d && Math.hypot(e.clientX - d.x, e.clientY - d.y) < 4 && !e.target.closest("[data-hit]")) onSelect(null);
  };

  const [cx, cy] = iso(scene.core.pos[0], scene.core.pos[2]);
  return (
    <svg ref={svgRef} className="twin2d" width="100%" height="100%" viewBox={`${vb.x} ${vb.y} ${vb.w} ${vb.h}`}
      onWheel={onWheel} onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} onPointerLeave={() => { drag.current = null; }}
      role="img" aria-label="Topologie du réseau en vue isométrique" style={{ touchAction: "none", userSelect: "none" }}>
      <g>
        {tiles.map(([x, z], i) => {
          const h = shading.heights[i];
          const pts = HEX_PTS.map(([dx, dz]) => iso(x + dx, z + dz, h).join(",")).join(" ");
          return <polygon key={i} points={pts} fill={rgb(shading.colors, i)} stroke="#FFFFFF" strokeWidth="1" />;
        })}
      </g>

      {/* backhaul gNB -> cœur */}
      {scene.gnbs.map((g) => {
        const [ax, ay] = iso(g.pos[0], g.pos[2], ANT + 0.4);
        const dim = hl && !hl.gnbs.has(g.id);
        return <path key={`bh-${g.id}`} d={`M${ax},${ay} Q${(ax + cx) / 2},${Math.min(ay, cy) - 70} ${cx},${cy - 26}`}
          fill="none" stroke="#2456D8" strokeWidth="1.6" strokeDasharray="6 5" opacity={dim ? 0.15 : 0.55} className="flow" />;
      })}

      {/* liens d'accès */}
      {layers.links && ues.map((u) => {
        const g = gp[u.gnb];
        if (!g) return null;
        const [ux, uy] = iso(u.pos[0], u.pos[2], 0.32);
        const [gx, gy] = iso(g[0], g[2], ANT);
        const col = u.alert ? (u.alert === "critical" ? "#D23B3B" : "#D97C06") : SLICE_COLOR[u.slice];
        return <line key={`l-${u.id}`} x1={ux} y1={uy} x2={gx} y2={gy} stroke={col} strokeWidth="1.2"
          opacity={hl && !hl.ues.has(u.id) ? 0.1 : 0.55} style={{ transition: "all .9s cubic-bezier(.23,1,.32,1)" }} />;
      })}
      {layers.links && ues.filter(predictsHandover).map((u) => {
        const g = gp[u.ho_target];
        if (!g) return null;
        const [ux, uy] = iso(u.pos[0], u.pos[2], 0.32);
        const [gx, gy] = iso(g[0], g[2], ANT);
        return <line key={`p-${u.id}`} x1={ux} y1={uy} x2={gx} y2={gy} stroke="#D97C06" strokeWidth="1.4" strokeDasharray="4 4" opacity="0.85" />;
      })}

      {/* cœur 5G */}
      <g data-hit="core" onClick={(e) => { e.stopPropagation(); onSelect({ kind: "core", id: scene.core.id }); }} style={{ cursor: "pointer" }}>
        <polygon points={`${cx - 34},${cy} ${cx},${cy - 18} ${cx + 34},${cy} ${cx},${cy + 18}`} transform="translate(0,-26)" fill={selection?.kind === "core" ? "#2456D8" : "#FFFFFF"} stroke="#1B2B4B" strokeWidth="1" />
        <polygon points={`${cx - 34},${cy - 26} ${cx},${cy - 8} ${cx},${cy + 18} ${cx - 34},${cy}`} fill="#1B2B4B" />
        <polygon points={`${cx},${cy - 8} ${cx + 34},${cy - 26} ${cx + 34},${cy} ${cx},${cy + 18}`} fill="#2A3D63" />
      </g>

      {/* gNodeB */}
      {scene.gnbs.map((g) => {
        const [gx, gy] = iso(g.pos[0], g.pos[2]);
        const col = STATE_COLOR[g.state] || STATE_COLOR.normal;
        const sel = selection?.id === g.id;
        const dim = hl && !hl.gnbs.has(g.id);
        return (
          <g key={g.id} data-hit="gnb" data-gnb={g.id} onClick={(e) => { e.stopPropagation(); onSelect({ kind: "gnb", id: g.id }); }} style={{ cursor: "pointer" }} opacity={dim ? 0.45 : 1}>
            <ellipse cx={gx} cy={gy} rx={sel ? 30 : 24} ry={sel ? 15 : 12} fill="none" stroke={col} strokeWidth="2.5" className={g.state === "anomaly" ? "pulse" : ""} />
            <polygon points={`${gx - 15},${gy} ${gx},${gy - 8} ${gx + 15},${gy} ${gx},${gy + 8}`} fill="#FFFFFF" stroke="#B9C3D1" />
            <line x1={gx} y1={gy - 2} x2={gx} y2={gy - ANT * K + 4} stroke="#3B4A66" strokeWidth="3.5" strokeLinecap="round" />
            <line x1={gx - 6} y1={gy - 14} x2={gx} y2={gy - ANT * K * 0.55} stroke="#3B4A66" strokeWidth="1.5" />
            <line x1={gx + 6} y1={gy - 14} x2={gx} y2={gy - ANT * K * 0.55} stroke="#3B4A66" strokeWidth="1.5" />
            <rect x={gx - 10} y={gy - ANT * K - 6} width="6" height="15" rx="2" fill="#FFFFFF" stroke="#3B4A66" strokeWidth="1.2" />
            <rect x={gx + 4} y={gy - ANT * K - 6} width="6" height="15" rx="2" fill="#FFFFFF" stroke="#3B4A66" strokeWidth="1.2" />
            <circle cx={gx} cy={gy - ANT * K - 14} r="5" fill={col} stroke="#FFFFFF" strokeWidth="1.5" />
          </g>
        );
      })}

      {/* handovers en cours */}
      {handovers.map((h) => {
        const a = gp[h.from], b = gp[h.to];
        if (!a || !b) return null;
        const [ax, ay] = iso(a[0], a[2], ANT), [bx, by] = iso(b[0], b[2], ANT);
        return <path key={h.key} d={`M${ax},${ay} Q${(ax + bx) / 2},${Math.min(ay, by) - 90} ${bx},${by}`} fill="none"
          stroke="#7357E8" strokeWidth="2.4" className="ho-arc" />;
      })}

      {/* terminaux */}
      {ues.map((u) => {
        const [ux, uy] = iso(u.pos[0], u.pos[2], 0.32);
        const sel = selection?.id === u.id;
        const dim = hl && !hl.ues.has(u.id);
        const c = SLICE_COLOR[u.slice] || "#64748B";
        return (
          <g key={u.id} style={{ transform: `translate(${ux}px, ${uy}px)`, transition: "transform .9s cubic-bezier(.23,1,.32,1)", cursor: "pointer" }}
            onClick={(e) => { e.stopPropagation(); onSelect({ kind: "ue", id: u.id }); }} opacity={dim ? 0.3 : 1} data-hit="ue" data-ue={u.id}>
            {u.alert && <circle r="11" fill="none" stroke={u.alert === "critical" ? "#D23B3B" : "#D97C06"} strokeWidth="2" className="pulse" />}
            {sel && <circle r="13" fill="none" stroke="#0F1B33" strokeWidth="1.5" />}
            {u.slice === "mMTC" ? <rect x="-4.5" y="-4.5" width="9" height="9" rx="1.5" fill={c} />
              : u.slice === "URLLC" ? <rect x="-3.5" y="-6" width="7" height="12" rx="3.5" fill={c} />
                : <circle r="5" fill={c} />}
            {sel && <Label x={0} y={-22} title={u.id} />}
          </g>
        );
      })}
      {/* étiquettes au premier plan */}
      {layers.labels && (
        <g>
          <Label x={cx} y={cy - 56} title={scene.core.label || "5GC"} />
          {scene.gnbs.map((g) => {
            const [gx, gy] = iso(g.pos[0], g.pos[2]);
            return <g key={`lb-${g.id}`} opacity={hl && !hl.gnbs.has(g.id) ? 0.45 : 1}>
              <Label x={gx} y={gy - ANT * K - 34} title={gnbName(g.id)} sub={`${Math.round((g.load || 0) * 100)} % · ${g.n_ue} UE`} /></g>;
          })}
        </g>
      )}
    </svg>
  );
}

function Label({ x, y, title, sub }) {
  const w = Math.max(title.length * 6.6 + (sub ? sub.length * 6 + 10 : 0) + 16, 40);
  return (
    <g transform={`translate(${x},${y})`} pointerEvents="none">
      <rect x={-w / 2} y="-11" width={w} height="22" rx="6" fill="#FFFFFF" stroke="#E4E8EE" />
      <text x={sub ? -w / 2 + 8 : 0} y="4" fontSize="11.5" fontWeight="600" fill="#0F1B33" textAnchor={sub ? "start" : "middle"}>
        {title}{sub && <tspan fontWeight="400" fill="#6A768B" dx="6">{sub}</tspan>}
      </text>
    </g>
  );
}
