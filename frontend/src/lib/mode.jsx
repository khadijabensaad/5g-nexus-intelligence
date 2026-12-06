import { createContext, useContext, useEffect, useState } from "react";

// Mode d'explication : « beginner » (définitions simples, exemples) ou « technical » (protocoles, adresses, logs).
const Ctx = createContext({ mode: "beginner", setMode: () => {} });

export function ModeProvider({ children }) {
  const [mode, setMode] = useState(() => {
    try { return localStorage.getItem("nx.mode") || "beginner"; } catch { return "beginner"; }
  });
  useEffect(() => { try { localStorage.setItem("nx.mode", mode); } catch { /* stockage indisponible */ } }, [mode]);
  return <Ctx.Provider value={{ mode, setMode }}>{children}</Ctx.Provider>;
}

export const useMode = () => useContext(Ctx);
export const useBeginner = () => useContext(Ctx).mode === "beginner";

/** Contenu visible seulement en mode Débutant. */
export function Learn({ children }) {
  return useBeginner() ? children : null;
}
/** Contenu visible seulement en mode Technique. */
export function Tech({ children }) {
  return useBeginner() ? null : children;
}
