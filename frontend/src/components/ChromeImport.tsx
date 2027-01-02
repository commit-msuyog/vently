import { useState } from "react";
import type { components } from "../api/schema";

export type Capture = NonNullable<components["schemas"]["ApplicationPrepareRequest"]["browser_capture"]>;

export function readScan(): Promise<Capture> {
  return new Promise((resolve, reject) => {
    function cleanup() {
      window.clearTimeout(timer);
      window.removeEventListener("message", receive);
    }
    function receive(event: MessageEvent) {
      if (event.source !== window || event.origin !== location.origin ||
          event.data?.action !== "vently-capture") return;
      cleanup();
      const scan = event.data.result;
      if (scan?.capture_id && Array.isArray(scan.fields) && scan.fields.length) resolve(scan);
      else reject(new Error(typeof scan === "string" ? scan : "Reload Vently and scan again."));
    }
    const timer = window.setTimeout(() => {
      cleanup();
      reject(new Error("Reload the extension and this page, then scan again."));
    }, 4000);
    window.addEventListener("message", receive);
    window.postMessage({ action: "vently-read" }, location.origin);
  });
}

export function ChromeImport({job, disabled, onImport}: {
  job: string; disabled: boolean; onImport: (scan: Capture) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  return <div className="stack">
    <strong>Does the employer require sign-in?</strong>
    <p className="muted">Sign in on the employer’s site. Once the form appears, click the
      Vently extension icon. Look for OK and keep that tab open. Import within 15 minutes.
      ERR means Chrome couldn’t identify one supported form.</p>
    <button type="button" disabled={disabled || busy} onClick={async () => {
      setBusy(true);
      setError("");
      try {
        const scan = await readScan();
        if (window.confirm("Is " + scan.origin + " the correct site for " + job +
          "? Import " + scan.fields.length + " field descriptions and replace the current draft?"))
          onImport(scan);
      } catch (err) { setError(String(err)); }
      finally { setBusy(false); }
    }}>{busy ? "Checking Chrome…" : "Import from Chrome"}</button>
    {error && <p role="alert">{error}</p>}
  </div>;
}
