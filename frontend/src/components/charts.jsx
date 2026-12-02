import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { fmt } from "../lib/format";

// Graphiques SVG légers (pas de bibliothèque) : axes discrets, une info par graphique, survol précis.

function useWidth() {
  const ref = useRef(null);
  const [w, setW] = useState(600);
  useLayoutEffect(() => {
    if (!ref.current) return undefined;
    const ro = new ResizeObserver(([e]) => setW(Math.max(120, Math.floor(e.contentRect.width))));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

// nombre de décimales adapté au pas des graduations (évite « 0 0 0 » sur de petites valeurs)
const tickDigits = (ticks) => {
  const step = ticks.length > 1 ? Math.abs(ticks[1] - ticks[0]) : 1;
  return step >= 1 ? 0 : Math.min(4, Math.ceil(-Math.log10(step)));
};

function niceTicks(min, max, n = 4) {
  if (!Number.isFinite(min) || !Number.isFinite(max)) return [0, 1];
  if (min === max) { max = min + 1; }
  const span = max - min;
  const step0 = span / n;
  const mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= step0) || step0;
  const lo = Math.floor(min / step) * step;
  const hi = Math.ceil(max / step) * step;
  const out = [];
  for (let v = lo; v <= hi + step / 2; v += step) out.push(+v.toFixed(10));
  return out;
}

export function Legend({ series }) {
  return (
    <div className="legend">
      {series.map((s) => <span key={s.key}><i style={{ background: s.color, opacity: s.dash ? 0.7 : 1 }} />{s.label}</span>)}
    </div>
  );
}

export function LineChart({ data = [], x = "t", series, height = 200, unit = "", yMin, yMax, formatX = (v, _i) => v,
  markers = [], area = false, refLine }) {
  const [ref, W] = useWidth();
  const [hover, setHover] = useState(null);
  const m = { l: 44, r: 12, t: 10, b: 24 };
  const iw = W - m.l - m.r, ih = height - m.t - m.b;
  const vals = data.flatMap((d) => series.map((s) => d[s.key])).filter((v) => typeof v === "number" && Number.isFinite(v));
  const lo = yMin ?? Math.min(0, ...vals);
  const hiRaw = yMax ?? Math.max(...vals, refLine?.y ?? -Infinity, lo + 1);
  const ticks = niceTicks(lo, hiRaw);
  const y0 = ticks[0], y1 = ticks[ticks.length - 1];
  const sx = (i) => m.l + (data.length <= 1 ? iw / 2 : (i * iw) / (data.length - 1));
  const sy = (v) => m.t + ih - ((v - y0) / (y1 - y0 || 1)) * ih;
  const paths = useMemo(() => series.map((s) => {
    let d = "", started = false;
    data.forEach((p, i) => {
      const v = p[s.key];
      if (typeof v !== "number" || !Number.isFinite(v)) { started = false; return; }
      d += `${started ? "L" : "M"}${sx(i).toFixed(1)},${sy(v).toFixed(1)}`;
      started = true;
    });
    return d;
  }), [data, series, W, y0, y1]); // eslint-disable-line react-hooks/exhaustive-deps
  const xLabels = data.length ? [0, Math.floor((data.length - 1) / 2), data.length - 1].filter((v, i, a) => a.indexOf(v) === i) : [];
  const onMove = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    const px = e.clientX - r.left;
    if (!data.length) return;
    const i = Math.round(((px - m.l) / iw) * (data.length - 1));
    setHover(Math.max(0, Math.min(data.length - 1, i)));
  };
  return (
    <div className="chart" ref={ref}>
      <svg width={W} height={height} onMouseMove={onMove} onMouseLeave={() => setHover(null)} role="img">
        <g className="grid">{ticks.map((t) => <line key={t} x1={m.l} x2={W - m.r} y1={sy(t)} y2={sy(t)} />)}</g>
        <g className="axis">
          {ticks.map((t) => <text key={t} x={m.l - 8} y={sy(t) + 4} textAnchor="end">{fmt(t, tickDigits(ticks))}</text>)}
          {xLabels.map((i) => <text key={i} x={sx(i)} y={height - 6} textAnchor={i === 0 ? "start" : i === data.length - 1 ? "end" : "middle"}>{formatX(data[i]?.[x], i)}</text>)}
        </g>
        {refLine && (
          <g>
            <line x1={m.l} x2={W - m.r} y1={sy(refLine.y)} y2={sy(refLine.y)} stroke="#98A2B3" strokeDasharray="4 4" />
            <text x={W - m.r} y={sy(refLine.y) - 5} textAnchor="end" fontSize="11" fill="#6A768B">{refLine.label}</text>
          </g>
        )}
        {markers.map((i) => <rect key={`m${i}`} x={sx(i) - 1.5} y={m.t} width="3" height={ih} fill="#D97C06" opacity="0.35" />)}
        {area && series[0] && paths[0] && (
          <path d={`${paths[0]}L${sx(data.length - 1)},${m.t + ih}L${sx(0)},${m.t + ih}Z`} fill={series[0].color} opacity="0.08" />
        )}
        {series.map((s, k) => <path key={s.key} d={paths[k]} fill="none" stroke={s.color} strokeWidth={s.width || 1.8}
          strokeDasharray={s.dash ? "5 4" : undefined} strokeLinejoin="round" strokeLinecap="round" />)}
        {hover !== null && (
          <g>
            <line x1={sx(hover)} x2={sx(hover)} y1={m.t} y2={m.t + ih} stroke="#CFD6E0" />
            {series.map((s) => typeof data[hover]?.[s.key] === "number" &&
              <circle key={s.key} cx={sx(hover)} cy={sy(data[hover][s.key])} r="3.5" fill="#fff" stroke={s.color} strokeWidth="2" />)}
          </g>
        )}
      </svg>
      {hover !== null && data[hover] && (
        <div className="chart-tip" style={{ left: Math.min(sx(hover) + 12, W - 170), top: 8 }}>
          <div className="muted" style={{ marginBottom: 3 }}>{formatX(data[hover][x], hover)}</div>
          {series.map((s) => (
            <div key={s.key} className="row tight"><span className="dot" style={{ color: s.color }} />{s.label}
              <b style={{ marginLeft: "auto", paddingLeft: 12 }} className="num">{fmt(data[hover][s.key], 2)}{unit && ` ${unit}`}</b></div>
          ))}
        </div>
      )}
    </div>
  );
}

// Barres groupées ou empilées, verticales.
export function BarChart({ data = [], x = "label", series, height = 220, unit = "", stacked = false }) {
  const [ref, W] = useWidth();
  const [hover, setHover] = useState(null);
  const m = { l: 44, r: 10, t: 10, b: 26 };
  const iw = W - m.l - m.r, ih = height - m.t - m.b;
  const maxV = Math.max(1e-9, ...data.map((d) => stacked
    ? series.reduce((a, s) => a + (d[s.key] || 0), 0)
    : Math.max(...series.map((s) => d[s.key] || 0))));
  const ticks = niceTicks(0, maxV);
  const top = ticks[ticks.length - 1];
  const sy = (v) => m.t + ih - (v / top) * ih;
  const band = iw / Math.max(data.length, 1);
  const gap = Math.min(18, band * 0.25);
  // largeur de barre plafonnée : peu de catégories ne doit pas donner des blocs massifs
  const groupW = Math.min(band - gap, (stacked ? 1 : series.length) * 34);
  const bw = stacked ? groupW : groupW / series.length;
  return (
    <div className="chart" ref={ref}>
      <svg width={W} height={height} role="img" onMouseLeave={() => setHover(null)}>
        <g className="grid">{ticks.map((t) => <line key={t} x1={m.l} x2={W - m.r} y1={sy(t)} y2={sy(t)} />)}</g>
        <g className="axis">{ticks.map((t) => <text key={t} x={m.l - 8} y={sy(t) + 4} textAnchor="end">{fmt(t, tickDigits(ticks))}</text>)}</g>
        {data.map((d, i) => {
          let acc = 0;
          const x0 = m.l + i * band + (band - groupW) / 2;
          return (
            <g key={i} onMouseEnter={() => setHover(i)}>
              <rect x={m.l + i * band} y={m.t} width={band} height={ih} fill={hover === i ? "#F1F3F7" : "transparent"} />
              {series.map((s, k) => {
                const v = d[s.key] || 0;
                const y = stacked ? sy(acc + v) : sy(v);
                const h = stacked ? sy(acc) - sy(acc + v) : m.t + ih - sy(v);
                const bx = stacked ? x0 : x0 + k * bw;
                acc += v;
                return <rect key={s.key} x={bx + 1} y={y} width={Math.max(1, bw - 2)} height={Math.max(0, h)} rx="2" fill={s.color} opacity={s.opacity ?? 1} />;
              })}
              {(band >= 44 || i % Math.ceil(44 / band) === 0) && (
                <text x={m.l + i * band + band / 2} y={height - 7} textAnchor="middle" fontSize="11.5" fill="#6A768B">{d[x]}</text>
              )}
            </g>
          );
        })}
      </svg>
      {hover !== null && data[hover] && (
        <div className="chart-tip" style={{ left: Math.min(m.l + hover * band + band / 2 + 8, W - 170), top: 6 }}>
          <div className="muted" style={{ marginBottom: 3 }}>{data[hover][x]}</div>
          {series.map((s) => (
            <div key={s.key} className="row tight"><span className="dot" style={{ color: s.color }} />{s.label}
              <b style={{ marginLeft: "auto", paddingLeft: 12 }} className="num">{fmt(data[hover][s.key], 2)}{unit && ` ${unit}`}</b></div>
          ))}
        </div>
      )}
    </div>
  );
}

export function Sparkline({ values = [], color = "#2456D8", width = 140, height = 32 }) {
  const v = values.filter((n) => typeof n === "number" && Number.isFinite(n));
  if (v.length < 2) return <svg width={width} height={height} />;
  const lo = Math.min(...v), hi = Math.max(...v);
  const pts = v.map((n, i) => `${((i / (v.length - 1)) * (width - 2) + 1).toFixed(1)},${(height - 3 - ((n - lo) / (hi - lo || 1)) * (height - 6)).toFixed(1)}`);
  return (
    <svg width={width} height={height} className="spark" aria-hidden="true">
      <polyline points={pts.join(" ")} fill="none" stroke={color} strokeWidth="1.5" strokeLinejoin="round" />
      <circle cx={pts[pts.length - 1].split(",")[0]} cy={pts[pts.length - 1].split(",")[1]} r="2.5" fill={color} />
    </svg>
  );
}

// Barre horizontale empilée (ex. répartition d'une capacité entre slices)
export function StackBar({ parts, total, height = 10 }) {
  const t = total || parts.reduce((a, p) => a + (p.value || 0), 0) || 1;
  return (
    <div style={{ display: "flex", height, borderRadius: 99, overflow: "hidden", background: "var(--surface-2)" }}>
      {parts.map((p) => <div key={p.key} title={`${p.label} : ${fmt(p.value, 1)}`} style={{ width: `${(100 * (p.value || 0)) / t}%`, background: p.color }} />)}
    </div>
  );
}

export function Ring({ value = 0, size = 72, color = "#2456D8", label }) {
  const r = size / 2 - 5, c = 2 * Math.PI * r;
  return (
    <svg width={size} height={size} role="img" aria-label={label}>
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#EEF1F5" strokeWidth="6" />
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth="6" strokeLinecap="round"
        strokeDasharray={`${c * Math.max(0, Math.min(1, value))} ${c}`} transform={`rotate(-90 ${size / 2} ${size / 2})`}
        style={{ transition: "stroke-dasharray .5s cubic-bezier(.23,1,.32,1)" }} />
      <text x="50%" y="53%" textAnchor="middle" dominantBaseline="middle" fontSize={size / 4.2} fontWeight="600" fill="#0F1B33">
        {Math.round(value * 100)}%
      </text>
    </svg>
  );
}
