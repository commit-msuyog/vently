import { useState } from "react";
import { getToken } from "../auth/token";

async function request(path: string) {
  const response = await fetch((import.meta.env.VITE_API_URL || "") + "/api/v1/" + path, {
    headers: { Authorization: "Bearer " + getToken() }, cache: "no-store",
  });
  if (!response.ok) throw new Error((await response.json()).detail || "Could not load approved fields.");
  return response;
}

async function sendToBrowser(id: number) {
  const payload = await (await request("applications/" + id + "/browser-fields")).json();
  if (payload.resume && payload.items.some((item: {field: {type: string}}) => item.field.type === "file")) {
    const pdf = await (await request("resumes/" + payload.resume + "/download")).blob();
    payload.pdf = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result).split(",")[1]);
      reader.onerror = () => reject(new Error("Unable to read resume."));
      reader.readAsDataURL(pdf);
    });
  }
  return new Promise<string>(resolve => {
    function finish(message: string) {
      window.clearTimeout(timer);
      window.removeEventListener("message", receive);
      resolve(message);
    }
    function receive(event: MessageEvent) {
      if (event.source === window && event.origin === location.origin && event.data?.action === "vently-result")
        finish(String(event.data.message));
    }
    const timer = window.setTimeout(() => finish("No response from Chrome. Check the new tab."), 40000);
    window.addEventListener("message", receive);
    window.postMessage({action:"vently-fill", payload}, location.origin);
  });
}

export function BrowserFill({id}: {id: number}) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  if (!document.documentElement.dataset.ventlyExtension) return null;
  return <div className="stack">
    <button type="button" disabled={busy} onClick={async () => {
      setBusy(true);
      setMessage("");
      try { setMessage(await sendToBrowser(id)); }
      catch (error) { setMessage(String(error)); }
      finally { setBusy(false); }
    }}>{busy ? "Opening application…" : "Fill in my Chrome tab"}</button>
    <span role="status">{message}</span>
  </div>;
}
