import React, { useEffect, useState } from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { installPageControls, SOFT_REFRESH_EVENT } from "./utils/pageControls";
import "./styles/global.css";
import "./styles/pages.css";
import "./styles/messenger.css";

installPageControls();

window.addEventListener("vite:preloadError", () => {
  try {
    if (!sessionStorage.getItem("ku_chunk_retry")) {
      sessionStorage.setItem("ku_chunk_retry", "1");
      window.location.reload();
    }
  } catch {
    window.location.reload();
  }
});

/**
 * Soft refresh root: remounts the App (re-fetching every page's content)
 * without reloading the document, so the logo splash is skipped.
 */
function SoftRefreshRoot() {
  const [refreshKey, setRefreshKey] = useState(0);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    let timer = null;
    const onSoftRefresh = () => {
      setRefreshing(true);
      setRefreshKey((k) => k + 1);
      if (timer) clearTimeout(timer);
      timer = setTimeout(() => setRefreshing(false), 900);
    };
    window.addEventListener(SOFT_REFRESH_EVENT, onSoftRefresh);
    return () => {
      window.removeEventListener(SOFT_REFRESH_EVENT, onSoftRefresh);
      if (timer) clearTimeout(timer);
    };
  }, []);

  return (
    <>
      {refreshing && <div className="ku-soft-refresh-bar" role="progressbar" aria-label="Refreshing" />}
      <App key={refreshKey} />
    </>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <ErrorBoundary>
      <SoftRefreshRoot />
    </ErrorBoundary>
  </React.StrictMode>
);

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}
