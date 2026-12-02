export const SLICES = ["eMBB", "URLLC", "mMTC"];
export const SLICE_COLOR = { eMBB: "#2456D8", URLLC: "#0B9BB0", mMTC: "#7357E8" };
export const SLICE_HINT = {
  eMBB: "Haut débit mobile (vidéo, navigation)",
  URLLC: "Faible latence, haute fiabilité (véhicules, robots)",
  mMTC: "Objets connectés massifs (capteurs)",
};
export const STATE_COLOR = { normal: "#12925A", congestion: "#D97C06", anomaly: "#D23B3B", maintenance: "#98A2B3" };
export const STATE_LABEL = { normal: "Opérationnel", congestion: "Charge élevée", anomaly: "Anomalie", maintenance: "Maintenance" };

export function fmt(v, d = 1) {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  if (typeof v !== "number") return String(v);
  return v.toLocaleString("fr-FR", { maximumFractionDigits: d, minimumFractionDigits: 0 });
}
export const pct = (v, d = 0) => (v === null || v === undefined ? "—" : `${fmt(v * 100, d)} %`);
export const time = (t) => {
  try { return new Date(t).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit", second: "2-digit" }); } catch { return t; }
};
export const gnbName = (id) => (id ? id.replace(/^gnb-/i, "gNB ") : "—");
export const ueName = (id) => (id ? id.replace(/^ue-/, "UE ").replace(/^imsi-/, "IMSI ") : "—");
