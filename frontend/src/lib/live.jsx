import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { api, wsUrl } from "./api";

// Flux temps réel : WebSocket /ws/live (reconnexion auto) avec repli en polling HTTP.
// Garde aussi un tampon des derniers événements (handovers, alertes) pour l'Overview et le jumeau.
const LiveCtx = createContext({ snap: null, transport: "connecting", events: [] });

export function LiveProvider({ children }) {
  const [snap, setSnap] = useState(null);
  const [transport, setTransport] = useState("connecting");
  const [events, setEvents] = useState([]);
  const lastT = useRef(-1);

  const accept = useCallback((s) => {
    if (!s || !s.gnbs) return;
    setSnap(s);
    if (s.t !== lastT.current && s.events?.length) {
      setEvents((prev) => [...s.events.slice().reverse(), ...prev].slice(0, 80));
    }
    lastT.current = s.t;
  }, []);

  useEffect(() => {
    let stop = false, retry = null, poll = null, ws = null;
    api.get("/api/network/events?limit=40").then((e) => setEvents(e)).catch(() => {});
    api.get("/api/network/snapshot").then(accept).catch(() => {});
    let evPoll = null;
    const startPoll = () => {
      if (poll) return;
      setTransport("polling");
      poll = setInterval(() => api.get("/api/network/snapshot").then((s) => { setTransport("polling"); accept(s); }).catch(() => setTransport("offline")), 1500);
      // en polling, des ticks peuvent être manqués : on relit le journal d'événements du backend
      evPoll = setInterval(() => api.get("/api/network/events?limit=60").then(setEvents).catch(() => {}), 3000);
    };
    const stopPoll = () => { clearInterval(poll); clearInterval(evPoll); poll = null; evPoll = null; };
    const connect = () => {
      if (stop) return;
      try {
        ws = new WebSocket(wsUrl());
        ws.onopen = () => { setTransport("websocket"); stopPoll(); };
        ws.onmessage = (e) => { try { accept(JSON.parse(e.data)); } catch { /* message invalide ignoré */ } };
        ws.onclose = () => { if (stop) return; startPoll(); retry = setTimeout(connect, 4000); };
        ws.onerror = () => ws.close();
      } catch {
        startPoll();
        retry = setTimeout(connect, 6000);
      }
    };
    connect();
    return () => { stop = true; clearTimeout(retry); stopPoll(); if (ws) ws.close(); };
  }, [accept]);

  return <LiveCtx.Provider value={{ snap, transport, events }}>{children}</LiveCtx.Provider>;
}

export const useLive = () => useContext(LiveCtx);

// Requête périodique ; ms = 0 -> une seule fois.
export function usePoll(fn, ms = 3000, deps = []) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const fnRef = useRef(fn);
  fnRef.current = fn;
  const seq = useRef(0);
  const run = useCallback(() => {
    const id = ++seq.current;                       // ignore les réponses périmées (changement de filtre)
    return fnRef.current()
      .then((d) => { if (id === seq.current) { setData(d); setError(null); } })
      .catch((e) => { if (id === seq.current) setError(e.message); })
      .finally(() => { if (id === seq.current) setLoading(false); });
  }, []);
  useEffect(() => {
    setLoading(true);
    run();
    if (!ms) return undefined;
    const id = setInterval(run, ms);
    return () => clearInterval(id);
  }, [run, ms, ...deps]); // eslint-disable-line react-hooks/exhaustive-deps
  return { data, error, loading, reload: run, setData };
}

export function useAsync() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const run = useCallback(async (fn) => {
    setBusy(true); setError(null);
    try { return await fn(); } catch (e) { setError(e.message); return null; } finally { setBusy(false); }
  }, []);
  return { busy, error, run, setError };
}
