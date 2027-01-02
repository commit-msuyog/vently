if (location.origin === "http://localhost:5173") {
  document.documentElement.dataset.ventlyExtension = "ready";
  window.addEventListener("message", async event => {
    if (event.source !== window || event.origin !== location.origin ||
        !["vently-fill", "vently-read"].includes(event.data?.action)) return;
    const result = await chrome.runtime.sendMessage(event.data).catch(() => null);
    if (event.data.action === "vently-read") {
      window.postMessage({action: "vently-capture", result}, location.origin);
      return;
    }
    window.postMessage({action: "vently-result", message: result || "Reload Vently and try again."}, location.origin);
  });
}
