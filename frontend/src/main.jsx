import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { RouterProvider } from "./lib/router";
import { LiveProvider } from "./lib/live";
import { ModeProvider } from "./lib/mode";
import { GlossaryProvider } from "./components/Glossary";
import "./styles/app.css";
import "./styles/lab.css";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <RouterProvider>
      <LiveProvider>
        <ModeProvider>
          <GlossaryProvider>
            <App />
          </GlossaryProvider>
        </ModeProvider>
      </LiveProvider>
    </RouterProvider>
  </React.StrictMode>
);
