if (location.origin === "http://localhost:5173") {
  document.documentElement.dataset.ventlyExtension = "ready";
  window.addEventListener("message", async event => {
    if (event.source !== window || event.origin !== location.origin ||
        event.data?.action !== "vently-fill") return;
    const result = await chrome.runtime.sendMessage(event.data).catch(() => null);
    window.postMessage({action: "vently-result", message: result || "Reload Vently and try again."}, location.origin);
  });
}
