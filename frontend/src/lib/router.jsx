import { createContext, useCallback, useContext, useEffect, useState } from "react";

// Routeur minimal (History API) : aucune dépendance, compatible avec le repli SPA de FastAPI.
const Ctx = createContext({ path: "/", query: new URLSearchParams(), navigate: () => {} });

const read = () => ({ path: window.location.pathname || "/", query: new URLSearchParams(window.location.search) });

export function RouterProvider({ children }) {
  const [loc, setLoc] = useState(read);
  useEffect(() => {
    const on = () => setLoc(read());
    window.addEventListener("popstate", on);
    return () => window.removeEventListener("popstate", on);
  }, []);
  const navigate = useCallback((to) => {
    if (to === window.location.pathname + window.location.search) return;
    window.history.pushState({}, "", to);
    setLoc(read());
  }, []);
  return <Ctx.Provider value={{ ...loc, navigate }}>{children}</Ctx.Provider>;
}

export const useRouter = () => useContext(Ctx);

export function Link({ to, children, className, ...rest }) {
  const { navigate } = useRouter();
  return (
    <a href={to} className={className} {...rest}
      onClick={(e) => { if (e.metaKey || e.ctrlKey || e.button !== 0) return; e.preventDefault(); navigate(to); }}>
      {children}
    </a>
  );
}
