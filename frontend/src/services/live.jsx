import { createContext, useContext, useEffect, useRef, useState, useCallback } from "react";
import { api, wsUrl } from "./api";

const LiveCtx = createContext({ snap: null, connected: false });

// Flux temps réel : WebSocket /ws/live avec reconnexion ; repli en polling HTTP si le WS est bloqué.
export function LiveProvider({ children }) {
  const [snap, setSnap] = useState(null);
  const [connected, setConnected] = useState(false);
  const wsRef = useRef(null);
  const pollRef = useRef(null);

  useEffect(() => {
    let stop = false;
    let retry = null;
    const startPoll = () => {
      if (pollRef.current) return;
      pollRef.current = setInterval(() => api.get("/api/network/snapshot").then(setSnap).catch(() => {}), 2000);
    };
    const stopPoll = () => { clearInterval(pollRef.current); pollRef.current = null; };
    const connect = () => {
      if (stop) return;
      try {
        const ws = new WebSocket(wsUrl());
        wsRef.current = ws;
        ws.onopen = () => { setConnected(true); stopPoll(); };
        ws.onmessage = (e) => { try { setSnap(JSON.parse(e.data)); } catch { /* ignore */ } };
        ws.onclose = () => { setConnected(false); startPoll(); retry = setTimeout(connect, 3000); };
        ws.onerror = () => ws.close();
      } catch {
        startPoll();
        retry = setTimeout(connect, 5000);
      }
    };
    connect();
    return () => { stop = true; clearTimeout(retry); stopPoll(); wsRef.current && wsRef.current.close(); };
  }, []);

  return <LiveCtx.Provider value={{ snap, connected }}>{children}</LiveCtx.Provider>;
}

export const useLive = () => useContext(LiveCtx);

// Requête périodique simple
export function usePoll(fn, ms = 3000, deps = []) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const run = useCallback(() => {
    return fn().then((d) => { setData(d); setError(null); }).catch((e) => setError(e.message)).finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => {
    run();
    if (!ms) return undefined;
    const id = setInterval(run, ms);
    return () => clearInterval(id);
  }, [run, ms]);
  return { data, error, loading, reload: run, setData };
}
