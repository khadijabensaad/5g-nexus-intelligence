// Icônes SVG intégrées (trait 1,6 px, 20×20) — aucune ressource externe : fonctionne hors ligne sur la VM.
const P = {
  overview: "M3.5 3.5h5.5v5.5H3.5zM11 3.5h5.5v3.5H11zM11 9h5.5v7.5H11zM3.5 11h5.5v5.5H3.5z",
  twin: "M10 2.5 3 6.5v7l7 4 7-4v-7zM3 6.5l7 4 7-4M10 10.5v7",
  data: "M3.5 5c0-1.4 2.9-2.5 6.5-2.5s6.5 1.1 6.5 2.5-2.9 2.5-6.5 2.5S3.5 6.4 3.5 5zm0 0v10c0 1.4 2.9 2.5 6.5 2.5s6.5-1.1 6.5-2.5V5M3.5 10c0 1.4 2.9 2.5 6.5 2.5s6.5-1.1 6.5-2.5",
  handover: "M3 7h11l-3-3M17 13H6l3 3",
  anomaly: "M10 3 2.5 16.5h15zM10 8v4M10 14.5v.5",
  optimizer: "M3 15.5h14M5.5 15.5V10M10 15.5V5M14.5 15.5V8",
  generative: "M10 2.5l1.6 4.4 4.4 1.6-4.4 1.6L10 14.5l-1.6-4.4L4 8.5l4.4-1.6zM15.5 13l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z",
  blockchain: "M3 4h6v5H3zM11 11h6v5h-6zM9 6.5h2.5a1.5 1.5 0 0 1 1.5 1.5v3",
  quantum: "M10 10m-1.3 0a1.3 1.3 0 1 0 2.6 0 1.3 1.3 0 1 0-2.6 0M3.5 6c1.8-3 10.7 2.2 13 8M16.5 6c-1.8-3-10.7 2.2-13 8M10 3c-3.4 0-3.4 14 0 14s3.4-14 0-14",
  settings: "M10 12.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5zM16.2 12.2l1.3 1-1.5 2.6-1.6-.6a6 6 0 0 1-1.7 1L12.5 18h-3l-.3-1.8a6 6 0 0 1-1.7-1l-1.6.6-1.5-2.6 1.3-1a6 6 0 0 1 0-2l-1.3-1L5.9 6.6l1.6.6a6 6 0 0 1 1.7-1l.3-1.7h3l.3 1.7a6 6 0 0 1 1.7 1l1.6-.6 1.5 2.6-1.3 1a6 6 0 0 1 0 2z",
  collapse: "M12 5l-5 5 5 5M3.5 3v14",
  expand: "M8 5l5 5-5 5M16.5 3v14",
  chevron: "M7.5 5l5 5-5 5",
  down: "M5 7.5l5 5 5-5",
  download: "M10 3v10M6 9.5l4 4 4-4M4 16.5h12",
  play: "M6 4l10 6-10 6z",
  refresh: "M16.5 9.5A6.5 6.5 0 1 1 14.6 5M16.5 3v4h-4",
  check: "M4.5 10.5l3.5 3.5 7.5-8",
  x: "M5 5l10 10M15 5 5 15",
  arrow: "M4 10h12M11.5 5.5 16 10l-4.5 4.5",
  layers: "M10 3 2.5 7 10 11l7.5-4zM2.5 10.5 10 14.5l7.5-4M2.5 13.5 10 17.5l7.5-4",
  target: "M10 10m-6.5 0a6.5 6.5 0 1 0 13 0 6.5 6.5 0 1 0-13 0M10 1.5v3M10 15.5v3M1.5 10h3M15.5 10h3",
  info: "M10 10m-7.5 0a7.5 7.5 0 1 0 15 0 7.5 7.5 0 1 0-15 0M10 9v4.5M10 6.3v.4",
  tower: "M10 8v10M7 18h6M10 8l-3 10M10 8l3 10M6.2 4.8a5.4 5.4 0 0 1 7.6 0M4 2.6a8.5 8.5 0 0 1 12 0M10 8m-1 0a1 1 0 1 0 2 0 1 1 0 1 0-2 0",
  device: "M6.5 2.5h7a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-7a1 1 0 0 1-1-1v-13a1 1 0 0 1 1-1zM9 15h2",
  core: "M3 4.5h14v4H3zM3 11.5h14v4H3zM6 6.5h.1M6 13.5h.1",
  sliders: "M4 5h7M15 5h1M4 10h2M10 10h6M4 15h9M17 15h-1M11 3v4M6 8v4M13 13v4",
  sparkle: "M10 3v3M10 14v3M3 10h3M14 10h3M5 5l2 2M13 13l2 2M15 5l-2 2M7 13l-2 2",
  shield: "M10 2.5l6 2.3v4.6c0 3.8-2.6 6.8-6 8.1-3.4-1.3-6-4.3-6-8.1V4.8z",
  clock: "M10 10m-7 0a7 7 0 1 0 14 0 7 7 0 1 0-14 0M10 6v4l2.5 2",
  external: "M8 4H4v12h12v-4M11 3h6v6M17 3l-8 8",
  plus: "M10 4v12M4 10h12",
  minus: "M4 10h12",
  dot3: "M5 10h.1M10 10h.1M15 10h.1",
  menu: "M3.5 5.5h13M3.5 10h13M3.5 14.5h13",
  book: "M10 5.5C8.5 4.2 6 3.8 3 4v11c3-.2 5.5.2 7 1.5 1.5-1.3 4-1.7 7-1.5V4c-3-.2-5.5.2-7 1.5zM10 5.5v11",
  lock: "M5.5 9h9v8h-9zM7.5 9V6.5a2.5 2.5 0 0 1 5 0V9",
  server: "M3.5 3.5h13v5h-13zM3.5 11.5h13v5h-13zM6.5 6h.1M6.5 14h.1M10 6h4M10 14h4",
  timeline: "M4 4v12M4 6h8M4 10h11M4 14h6M12 6m-1 0a1 1 0 1 0 2 0 1 1 0 1 0-2 0",
  terminal: "M3 4h14v12H3zM6 8l2.5 2L6 12M10 12.5h4",
  cube: "M10 2.5 16.5 6v8L10 17.5 3.5 14V6zM3.5 6 10 9.5 16.5 6M10 9.5v8",
  pause: "M7 4.5v11M13 4.5v11",
  skip: "M5 4.5l8 5.5-8 5.5zM15 4.5v11",
  shieldcheck: "M10 2.5l6 2.3v4.6c0 3.8-2.6 6.8-6 8.1-3.4-1.3-6-4.3-6-8.1V4.8zM7.3 10l2 2 3.5-4",
  bug: "M7 7.5h6v6a3 3 0 0 1-6 0zM8 7.5a2 2 0 0 1 4 0M3.5 10H7M13 10h3.5M4 15l3-1.5M16 15l-3-1.5M4 5.5 7 7M16 5.5 13 7",
  link: "M8.5 11.5a3 3 0 0 0 4.2 0l2.6-2.6a3 3 0 0 0-4.2-4.2l-1 1M11.5 8.5a3 3 0 0 0-4.2 0l-2.6 2.6a3 3 0 0 0 4.2 4.2l1-1",
};

export function Icon({ name, size = 18, stroke = 1.6, color = "currentColor", style }) {
  return (
    <svg width={size} height={size} viewBox="0 0 20 20" fill="none" stroke={color} strokeWidth={stroke}
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" style={style}>
      <path d={P[name] || P.info} />
    </svg>
  );
}
