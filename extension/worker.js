// This runs in an isolated world in the new tab. Never submit, click or overwrite answers.
async function populate({url, items, pdf}) {
  const deadline = Date.now() + 15000;
  let count = 0;
  const done = new Set();
  while (Date.now() < deadline && done.size < items.length) {
    if (location.href !== url) return "The destination changed. Check the new tab.";
    for (const [i, {field: f, value}] of items.entries()) {
      if (done.has(i)) continue;
      const matches = [...document.querySelectorAll("input,textarea,select")].filter(e => {
        if (e.localName !== f.tag || e.getAttribute("type") !== f.type) return false;
        const label = e.getAttribute("aria-label") || Array.from(e.labels || [], l => l.innerText).join(" ").trim();
        if (label && f.label && label !== f.label && !f.label.endsWith(" — " + label)) return false;
        return (f.id && e.id === f.id) || (f.name && e.name === f.name) || (label && label === f.label);
      });
      if (matches.length !== 1) continue;
      const e = matches[0];
      if (e.disabled || e.readOnly || ["password","hidden","checkbox","radio","submit","button"].includes(e.type)) continue;
      if (e.type === "file") {
        if (!pdf || e.files.length || f.field_category !== "resume_upload") continue;
        const dt = new DataTransfer();
        dt.items.add(new File([Uint8Array.from(atob(pdf), c => c.charCodeAt(0))], "resume.pdf", {type:"application/pdf"}));
        e.files = dt.files;
      } else {
        if (!e.getClientRects().length || e.value) continue;
        const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e), "value")?.set;
        if (!setter) continue;
        setter.call(e, String(value));
      }
      for (const type of ["input","change"]) e.dispatchEvent(new Event(type, {bubbles:true}));
      done.add(i);
      if (e.type === "file" ? e.files.length : e.value === String(value)) count++;
    }
    await new Promise(resolve => setTimeout(resolve, 350));
  }
  return count + " fields filled in Chrome. Check the new tab before submitting.";
}

async function openForm(payload) {
  const url = new URL(payload.url);
  if (url.protocol !== "https:" || url.username || url.password ||
      !chrome.runtime.getManifest().host_permissions.includes(url.origin + "/*"))
    return "This site is outside the extension’s supported boards.";
  const tab = await chrome.tabs.create({url: url.href});
  for (let i = 0; i < 80; i++) {
    await new Promise(resolve => setTimeout(resolve, 250));
    const current = await chrome.tabs.get(tab.id);
    if (current.status !== "complete" || current.url !== url.href) continue;
    const [out] = await chrome.scripting.executeScript({
      target: {tabId: tab.id}, func: populate, args: [payload]
    });
    return out.result;
  }
  return "Could not verify the application URL. Check the new tab.";
}

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (sender.origin !== "http://localhost:5173" || sender.frameId !== 0 || message.action !== "vently-fill") return;
  openForm(message.payload).then(reply, () => reply("Unable to fill this tab. Check extension permissions."));
  return true;
});
