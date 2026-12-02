import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { RouterProvider } from "./lib/router";
import { LiveProvider } from "./lib/live";
import "./styles/app.css";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <RouterProvider>
      <LiveProvider>
        <App />
      </LiveProvider>
    </RouterProvider>
  </React.StrictMode>
);
