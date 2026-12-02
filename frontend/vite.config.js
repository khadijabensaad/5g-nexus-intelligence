import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En développement (Windows ou VM), /api et /ws sont redirigés vers FastAPI.
// Changer NEXUS_BACKEND si le backend tourne sur la VM : ex. http://192.168.56.10:8000
const backend = process.env.NEXUS_BACKEND || "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    proxy: {
      "/api": { target: backend, changeOrigin: true },
      "/ws": { target: backend.replace("http", "ws"), ws: true },
    },
  },
  build: { outDir: "dist", chunkSizeWarningLimit: 2000 },
});
