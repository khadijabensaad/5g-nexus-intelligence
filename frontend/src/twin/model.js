// Logique pure du jumeau numérique (aucune dépendance 3D) : partagée par la scène 3D et la vue 2D.
// Toutes les positions viennent du backend (topologie + snapshot) ; ce module ne fait que les projeter.

export const WORLD = 24;            // taille (unités 3D) du plus grand côté de la zone
export const HEX_R = 0.62;          // rayon d'une tuile hexagonale
export const DEFAULT_AREA = { xmin: -250, xmax: 900, ymin: -250, ymax: 800 };

export function makeProjector(area) {
  const a = area && Number.isFinite(area.xmin) ? area : DEFAULT_AREA;
  const w = a.xmax - a.xmin, h = a.ymax - a.ymin;
  const s = WORLD / Math.max(w, h);
  const cx = (a.xmin + a.xmax) / 2, cy = (a.ymin + a.ymax) / 2;
  return {
    s,
    width: w * s,
    depth: h * s,
    coverage: 380 * s,                       // rayon de couverture indicatif d'un gNB (m -> unités)
    toScene: (x, y, height = 0) => [((x ?? cx) - cx) * s, height, ((y ?? cy) - cy) * s],
  };
}

// Grille hexagonale (hexagones « pointe en haut » vus du dessus) couvrant la zone
export function hexGrid(width, depth, r = HEX_R) {
  const tiles = [];
  const dx = Math.sqrt(3) * r, dz = 1.5 * r;
  const nx = Math.ceil(width / dx) + 2, nz = Math.ceil(depth / dz) + 2;
  for (let j = 0; j < nz; j++) {
    for (let i = 0; i < nx; i++) {
      const x = (i - nx / 2) * dx + (j % 2 ? dx / 2 : 0);
      const z = (j - nz / 2) * dz;
      if (Math.abs(x) <= width / 2 + r && Math.abs(z) <= depth / 2 + r) tiles.push([x, z]);
    }
  }
  return tiles;
}

const hex = (c) => [parseInt(c.slice(1, 3), 16) / 255, parseInt(c.slice(3, 5), 16) / 255, parseInt(c.slice(5, 7), 16) / 255];
const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];

export const TILE_BASE = "#EEF2F7";
export const TILE_TINT = { normal: "#BFD3F7", congestion: "#F6D3A3", anomaly: "#F3B9B9", maintenance: "#D9DEE6" };

/** Couleur et hauteur de chaque tuile selon la couverture, la charge et l'état des gNB. */
export function tileShading(tiles, gnbs, coverage, selectedGnb) {
  const base = hex(TILE_BASE);
  const colors = new Float32Array(tiles.length * 3);
  const heights = new Float32Array(tiles.length);
  tiles.forEach(([x, z], i) => {
    let best = 0, tint = base;
    for (const g of gnbs) {
      const d = Math.hypot(x - g.pos[0], z - g.pos[2]);
      if (d > coverage) continue;
      let k = Math.pow(1 - d / coverage, 0.85) * (0.45 + 0.55 * Math.min(g.load || 0, 1));
      if (g.id === selectedGnb) k = Math.min(1, k + 0.25);
      if (k > best) { best = k; tint = hex(TILE_TINT[g.state] || TILE_TINT.normal); }
    }
    const c = mix(base, tint, Math.min(1, best * 1.15));
    colors.set(c, i * 3);
    heights[i] = 0.1 + 0.08 * best;
  });
  return { colors, heights };
}

/** Projette le snapshot backend en objets de scène. */
export function buildScene(snap, proj) {
  if (!snap || !snap.core) return null;
  const core = { ...snap.core, pos: proj.toScene(snap.core.position?.[0], snap.core.position?.[1]) };
  const gnbs = (snap.gnbs || []).map((g) => ({ ...g, pos: proj.toScene(g.x, g.y) }));
  const gIndex = Object.fromEntries(gnbs.map((g) => [g.id, g]));
  const ues = (snap.ues || []).map((u) => ({ ...u, pos: proj.toScene(u.x, u.y, 0.32) }));
  return { core, gnbs, gIndex, ues };
}

/** Ensemble des éléments mis en avant par la sélection (gNB -> ses UE ; UE -> son gNB). */
export function highlightSet(scene, selection) {
  if (!scene || !selection) return null;
  if (selection.kind === "gnb") {
    return { gnbs: new Set([selection.id]), ues: new Set(scene.ues.filter((u) => u.gnb === selection.id).map((u) => u.id)) };
  }
  if (selection.kind === "ue") {
    const u = scene.ues.find((x) => x.id === selection.id);
    return u ? { gnbs: new Set([u.gnb, u.ho_target].filter(Boolean)), ues: new Set([u.id]) } : null;
  }
  if (selection.kind === "core") return { gnbs: new Set(scene.gnbs.map((g) => g.id)), ues: new Set() };
  return null;
}

export const isAlert = (u) => !!u.alert;
export const PRED_THRESHOLD = 0.5;
// décision du modèle (seuil optimisé à l'entraînement) ; repli sur 0,5 si absente
export const predictsHandover = (u) => (u.ho_decision != null ? !!u.ho_decision : (u.ho_prob ?? 0) >= PRED_THRESHOLD)
  && !!u.ho_target && u.ho_target !== u.gnb;

/** Handovers réussis du tick courant -> animations (durée de vie 2,4 s). */
export function handoversFromEvents(events, now) {
  return (events || [])
    .filter((e) => e.type === "handover" && e.success && e.from && e.to && e.from !== e.to)
    .map((e) => ({ key: `${e.ue_id}-${e.ts}`, ue: e.ue_id, from: e.from, to: e.to, start: now }));
}
export const HO_LIFETIME = 2400;

export function summarize(snap, events) {
  const ues = snap?.ues || [];
  const lat = ues.map((u) => u.latency).filter((v) => typeof v === "number");
  const since = Date.now() - 60000;
  return {
    ue: ues.length,
    latency: lat.length ? lat.reduce((a, b) => a + b, 0) / lat.length : null,
    throughput: ues.reduce((a, u) => a + (u.throughput || 0), 0),
    alerts: ues.filter(isAlert).length,
    handoversMin: (events || []).filter((e) => e.type === "handover" && e.success && new Date(e.ts).getTime() >= since).length,
  };
}
