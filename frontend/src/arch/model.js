// Données partagées par les vues 2D et 3D de l'explorateur d'architecture.
export const STATUS = {
  verified: { color: "#12925A", label: "Réel · vérifié", dash: false },
  declared: { color: "#2456D8", label: "Réel · non vérifié", dash: false },
  down: { color: "#D23B3B", label: "Indisponible", dash: false },
  simulated: { color: "#D97C06", label: "Simulé", dash: false },
  illustrative: { color: "#98A2B3", label: "Illustratif", dash: true },
  not_deployed: { color: "#98A2B3", label: "Non déployé", dash: true },
};

export const FILTERS = [
  { key: "cp", label: "Plan de contrôle" }, { key: "up", label: "Plan utilisateur" }, { key: "ran", label: "RAN" },
  { key: "core", label: "Cœur 5G" }, { key: "slicing", label: "Slicing" }, { key: "edge", label: "Edge" },
  { key: "blockchain", label: "Blockchain" }, { key: "security", label: "Sécurité" },
];

export const LAYERS = [
  { key: "users", label: "Terminaux" }, { key: "ran", label: "RAN" }, { key: "cp", label: "Plan de contrôle" },
  { key: "up", label: "Plan utilisateur" }, { key: "dn", label: "Réseau de données" }, { key: "extra", label: "Plateforme" },
];

export const PLANE_COLOR = { cp: "#7357E8", up: "#2456D8", radio: "#0B9BB0", edge: "#0B9BB0", extra: "#98A2B3" };

// Bandes de la vue 2D (cadre 1000 × 620), alignées sur les positions envoyées par le backend.
export const BANDS = [
  { key: "users", x: 18, y: 290, w: 120, h: 240, label: "Terminaux" },
  { key: "ran", x: 150, y: 290, w: 130, h: 240, label: "RAN" },
  { key: "cp", x: 330, y: 40, w: 652, h: 210, label: "5G Core · plan de contrôle" },
  { key: "up", x: 330, y: 300, w: 420, h: 220, label: "5G Core · plan utilisateur" },
  { key: "dn", x: 762, y: 300, w: 220, h: 220, label: "Réseau de données" },
  { key: "extra", x: 110, y: 542, w: 780, h: 62, label: "Plateforme" },
];

/** Résout les identifiants génériques des procédures (ue, gnb, gnb_t) vers des nœuds réels de la vue. */
export function makeResolver(nodes, focusUe) {
  const ids = new Set(nodes.map((n) => n.id));
  const ues = nodes.filter((n) => n.type === "ue");
  const gnbs = nodes.filter((n) => n.type === "gnb" && n.id !== "gnb_t");
  const ue = (focusUe && ids.has(focusUe) && focusUe) || ues[0]?.id;
  const ueNode = nodes.find((n) => n.id === ue);
  const gnb = (ueNode?.facts?.gnb && ids.has(ueNode.facts.gnb) && ueNode.facts.gnb) || gnbs[0]?.id;
  const gnbT = ids.has("gnb_t") ? "gnb_t" : gnbs.find((g) => g.id !== gnb)?.id || gnb;
  return (id) => (id === "ue" ? ue : id === "gnb" ? gnb : id === "gnb_t" ? gnbT : id);
}

/** Ensemble des nœuds mis en avant (filtre, liens N2/N3, procédure). null = aucun filtrage. */
export function highlight({ nodes, edges, filter, linksOf, step, resolve }) {
  if (step) return new Set([resolve(step.from), resolve(step.to)]);
  if (linksOf) {
    const s = new Set([linksOf]);
    edges.filter((e) => e.from === linksOf || e.to === linksOf).forEach((e) => { s.add(e.from); s.add(e.to); });
    return s;
  }
  if (filter) return new Set(nodes.filter((n) => n.tags.includes(filter)).map((n) => n.id));
  return null;
}
