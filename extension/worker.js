// This runs in an isolated world in the new tab. Never submit, click or overwrite answers.
async function populate({url, items, pdf, capture_id}) {
  const scan = capture_id && globalThis.ventlyScan;
  const changed = () => capture_id
    ? (!scan || scan.id !== capture_id || scan.href !== location.href ||
       url !== location.origin + "/" || Date.now() >= scan.expires)
    : location.href !== url;
  if (changed()) return "The destination changed. Scan again.";
  const deadline = Date.now() + 15000;
  let count = 0;
  const done = new Set();
  while (Date.now() < deadline && done.size < items.length) {
    if (changed()) return "The destination changed. Check the new tab.";
    for (const [i, {field: f, value}] of items.entries()) {
      if (done.has(i)) continue;
      if (changed()) return "The destination changed. Scan again.";
      const matches = [...document.querySelectorAll("input,textarea,select")].filter(e => {
        if (scan && (scan.nodes[f.slot] !== e || !scan.valid(e, f.slot))) return false;
        if (e.localName !== f.tag || (scan ? (e.localName === "input" ? e.type : null) : e.getAttribute("type")) !== f.type) return false;
        if (scan) return true;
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
    if (scan) break;
    await new Promise(resolve => setTimeout(resolve, 350));
  }
  if (scan) return count + " of " + items.length + " suggested fields filled. Check the original tab before submitting.";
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

// Isolated world only. Keep URLs, node references and answers out of messages.
function scanForm(id, expires) {
  delete globalThis.ventlyScan;
  if (location.protocol !== "https:" || location.port) return null;
  const eligible = e => !e.disabled && !e.readOnly &&
    (e.type === "file" || (e.getClientRects().length && getComputedStyle(e).visibility === "visible")) &&
    !/password|one-time-code|cc-|username/i.test(e.autocomplete || "") &&
    !/captcha|turnstile|verification.code|\botp\b/i.test(e.name + " " + e.id) &&
    (e.localName === "textarea" || e.localName === "select" ||
     ["text","email","tel","url","number","date","file","checkbox","radio"].includes(e.type));
  const forms = [...document.forms].filter(form =>
    !form.querySelector('input[type=password],input[autocomplete="one-time-code"]') &&
    form.querySelector('input[type=file],input[type=email],input[autocomplete=email],input[name*="email" i]'));
  if (forms.length !== 1) return null;
  const form = forms[0];
  const nodes = [...form.querySelectorAll("input,textarea,select")].filter(eligible);
  if (!nodes.length || nodes.length > 120) return null;
  function describe(e) {
    const label = e.getAttribute("aria-label") || [...(e.labels || [])].map(l => {
      const copy = l.cloneNode(true);
      copy.querySelectorAll("input,textarea,select,script,style").forEach(child => child.remove());
      return copy.textContent.trim();
    }).join(" ");
    return {tag:e.localName, type:e.localName === "input" ? e.type : null,
      name:e.name, id:e.id, required:e.required, label:label.slice(0,400),
      placeholder:(e.placeholder || "").slice(0,400)};
  }
  const fields = nodes.map(describe);
  const action = form.action;
  globalThis.ventlyScan = {id, expires, nodes, href:location.href,
    valid: (e, i) => e.form === form && form.action === action && eligible(e) &&
      !form.querySelector('input[type=password]') &&
      JSON.stringify(describe(e)) === JSON.stringify(fields[i])};
  return {capture_id:id, origin:location.origin, fields};
}

chrome.action.onClicked.addListener(async tab => {
  const tabId = tab.id;
  await chrome.storage.session.remove("pending");
  try {
    const expires = Date.now() + 15 * 60000;
    const [out] = await chrome.scripting.executeScript({
      target:{tabId}, func:scanForm, args:[crypto.randomUUID(), expires]
    });
    if (!out.result || !out.documentId) throw new Error("No unique form");
    await chrome.storage.session.set({pending:{
      tabId, documentId:out.documentId, expires, capture:out.result
    }});
    await chrome.action.setBadgeText({tabId, text:"OK"});
  } catch {
    await chrome.action.setBadgeText({tabId, text:"ERR"});
  }
});

async function handle(message) {
  const payload = message.payload;
  if (message.action === "vently-fill" && !payload.capture_id) return openForm(payload);
  const {pending} = await chrome.storage.session.get("pending");
  if (!pending || Date.now() >= pending.expires) {
    await chrome.storage.session.remove("pending");
    return "Click the Vently icon on the signed-in application form, then import again.";
  }
  if (message.action === "vently-read") return pending.capture;
  const {capture, tabId, documentId} = pending;
  if (capture.capture_id !== payload.capture_id || capture.origin + "/" !== payload.url)
    return "This scan belongs to another form. Scan and import again.";
  const [out] = await chrome.scripting.executeScript({
    target:{tabId, documentIds:[documentId]}, func:populate, args:[payload]
  });
  return out.result;
}

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (sender.origin !== "http://localhost:5173" || sender.frameId !== 0 ||
      !["vently-fill","vently-read"].includes(message.action)) return;
  handle(message).then(reply, () => reply("Tab unavailable. Scan and import again."));
  return true;
});
