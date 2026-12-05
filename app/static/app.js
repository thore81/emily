"use strict";
// Emily – voice and text chat (milestone 3: daily limit, name from the parents' area).
// All text is inserted with textContent: no HTML, no links.
// Audio is recorded in memory, sent once to the server and dropped.

const MAX = 300;
const MAX_SEKUNDEN = 30;
const verlauf = document.getElementById("verlauf");
const hinweis = document.getElementById("hinweis");
const form = document.getElementById("eingabe");
const input = document.getElementById("text");
const zaehler = document.getElementById("zaehler");
const senden = document.getElementById("senden");
const sprechtaste = document.getElementById("sprechtaste");
const untertitelKnopf = document.getElementById("untertitel");
let beschaeftigt = false;
let NAME = "Emily";
let beendet = false;
let baldGezeigt = false;

// ---------- Darstellung ----------

function nachUnten() {
  requestAnimationFrame(() => { verlauf.scrollTop = verlauf.scrollHeight; });
}

function blaseKind(text) {
  const div = document.createElement("div");
  div.className = "blase kind";
  const p = document.createElement("p");
  p.textContent = text;
  div.appendChild(p);
  verlauf.appendChild(div);
  nachUnten();
}

function blaseEmily(zeilen, tonId) {
  const div = document.createElement("div");
  div.className = "blase emily";
  for (const z of zeilen) {
    const p = document.createElement("p");
    p.className = z.lang === "de" ? "de" : "en";
    p.lang = z.lang === "de" ? "de" : "en-GB";
    p.textContent = z.text;
    div.appendChild(p);
  }
  if (tonId) {
    document.querySelectorAll(".nochmal").forEach((b) => b.remove());
    const b = document.createElement("button");
    b.type = "button";
    b.className = "nochmal";
    b.textContent = "🔊 Nochmal hören";
    b.addEventListener("click", () => sprich(tonId, zeilen.length));
    div.appendChild(b);
  }
  verlauf.appendChild(div);
  nachUnten();
}

function zeigeVerlauf(eintraege) {
  verlauf.replaceChildren();
  for (const e of eintraege) {
    if (e.wer === "kind") blaseKind(e.text);
    else blaseEmily(e.zeilen || []);
  }
}

function setzeBeschaeftigt(an, text) {
  beschaeftigt = an;
  senden.disabled = an;
  sprechtaste.disabled = an;
  if (text !== undefined) hinweis.textContent = text;
}

function aktualisiereZaehler() {
  const n = input.value.length;
  zaehler.textContent = `${n} / ${MAX}`;
  zaehler.classList.toggle("voll", n >= MAX);
}

// ---------- Untertitel ----------

function setzeUntertitel(an) {
  document.body.classList.toggle("ohne-untertitel", !an);
  untertitelKnopf.setAttribute("aria-pressed", an ? "true" : "false");
  untertitelKnopf.textContent = an ? "Untertitel: an" : "Untertitel: aus";
  sessionStorage.setItem("untertitel", an ? "1" : "0");
}
untertitelKnopf.addEventListener("click", () => setzeUntertitel(document.body.classList.contains("ohne-untertitel")));

// ---------- Sprachausgabe ----------

const player = new Audio();
let wiedergabe = 0; // increases on every new playback; older ones stop

function stoppeWiedergabe() {
  wiedergabe += 1;
  player.pause();
}

async function holeTon(tonId, n) {
  const r = await fetch(`api/ton/${tonId}/${n}`, { credentials: "same-origin" });
  if (!r.ok) throw new Error("ton");
  return URL.createObjectURL(await r.blob());
}

function spiele(url) {
  return new Promise((resolve, reject) => {
    player.src = url;
    player.onended = () => resolve();
    player.onerror = () => reject(new Error("abspielen"));
    player.play().then(() => {
      if (messung.start) {
        console.debug(`Emily: erster Ton nach ${Math.round(performance.now() - messung.start)} ms`);
        window.emilyMessung = Math.round(performance.now() - messung.start);
        messung.start = 0;
      }
    }).catch(reject);
  });
}

async function sprich(tonId, anzahl) {
  stoppeWiedergabe();
  const meine = wiedergabe;
  let naechste = holeTon(tonId, 0);
  for (let n = 0; n < anzahl; n += 1) {
    let url;
    try { url = await naechste; } catch (_) { return; }
    if (meine !== wiedergabe) { URL.revokeObjectURL(url); return; }
    if (n + 1 < anzahl) naechste = holeTon(tonId, n + 1); // fetch the next line while this one plays
    try { await spiele(url); } catch (_) { URL.revokeObjectURL(url); return; }
    URL.revokeObjectURL(url);
    if (meine !== wiedergabe) return;
  }
}

// ---------- Server ----------

async function post(url, body) {
  const r = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    body: JSON.stringify(body || {}),
  });
  let data = {};
  try { data = await r.json(); } catch (_) { /* ignore */ }
  return { ok: r.ok, status: r.status, data };
}

// ---------- Zeitlimit ----------

function zeigeEnde() {
  if (beendet) return;
  beendet = true;
  stoppeWiedergabe();
  if (recorder && recorder.state === "recording") { recorder.onstop = null; recorder.stop(); recorder = null; }
  if (stream) { stream.getTracks().forEach((t) => t.stop()); stream = null; }
  document.getElementById("gespraech").hidden = true;
  document.getElementById("ende").hidden = false;
}

function pruefeEnde(r) {
  if (r.status === 403 && r.data && r.data.ende) { zeigeEnde(); return true; }
  return false;
}

async function puls() {
  if (beendet || document.visibilityState !== "visible") return;
  try {
    const r = await post("api/puls", {});
    if (!r.ok) return;
    if (r.data.ende) zeigeEnde();
    else if (r.data.bald && !baldGezeigt) {
      baldGezeigt = true;
      if (!beschaeftigt) hinweis.textContent = "Gleich ist die Zeit für heute um.";
    }
  } catch (_) { /* offline: try again later */ }
}

function zeigeAntwort(data) {
  blaseKind(data.gesendet);
  const zeilen = data.zeilen || [];
  blaseEmily(zeilen, data.ton);
  zeigeWoerter(data.woerter);
  if (data.ton) sprich(data.ton, zeilen.length);
}

// ---------- Wortliste (pro Sitzung, nur im Speicher) ----------

let woerter = [];

function zeigeWoerter(liste) {
  if (!Array.isArray(liste)) return;
  const bekannt = new Set(woerter.map((w) => w.en));
  woerter = liste.filter((w) => w && typeof w.en === "string" && typeof w.de === "string");
  const tbody = document.getElementById("woerter-liste");
  tbody.replaceChildren();
  for (const w of woerter) {
    const tr = document.createElement("tr");
    if (bekannt.size && !bekannt.has(w.en)) tr.className = "neu";
    const en = document.createElement("td");
    en.lang = "en-GB";
    en.textContent = w.en;
    const de = document.createElement("td");
    de.textContent = w.de;
    tr.append(en, de);
    tbody.appendChild(tr);
  }
  const leer = woerter.length === 0;
  document.getElementById("woerter-leer").hidden = !leer;
  document.getElementById("woerter-tabelle").hidden = leer;
  document.getElementById("woerter-download").hidden = leer;
}

// Worksheet as a standalone HTML file (no scripts), made here in the browser; nothing goes to the server.
function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function gemischt(liste) {
  const a = liste.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

function salat(wort) {
  const buchstaben = wort.toLowerCase().split("");
  for (let versuch = 0; versuch < 10; versuch++) {
    const m = gemischt(buchstaben).join("");
    if (m !== wort.toLowerCase()) return m.split("").join(" ");
  }
  return buchstaben.reverse().join(" ");
}

function uebungsblatt() {
  const datum = new Date().toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric" });
  const w = woerter.slice();
  const buchstaben = "abcdefghijklmnopqrstuvwxyz";
  const rechts = gemischt(w.map((x, i) => ({ de: x.de, nr: i + 1 })));
  const salatWoerter = w.filter((x) => /^[A-Za-z]{3,}$/.test(x.en));

  let html = `<!doctype html><html lang="de"><head><meta charset="utf-8"><title>Meine neuen Wörter – ${esc(datum)}</title>
<style>
body { font-family: "Segoe UI", system-ui, sans-serif; font-size: 13pt; line-height: 1.5; color: #222; max-width: 46rem; margin: 2rem auto; padding: 0 1rem; }
h1 { font-size: 1.6rem; margin: 0 0 0.2rem; } h2 { font-size: 1.2rem; margin: 1.6rem 0 0.5rem; border-bottom: 2px solid #3f7a9e; padding-bottom: 0.2rem; }
.klein { color: #666; font-size: 0.9rem; margin: 0; }
table { border-collapse: collapse; width: 100%; } td, th { padding: 0.35rem 0.5rem; border-bottom: 1px solid #ccc; text-align: left; vertical-align: top; }
th { font-size: 0.85rem; color: #666; } .linie { border-bottom: 1px solid #555; display: inline-block; min-width: 12rem; height: 1.2em; }
.paare td { border: 0; padding: 0.3rem 0.5rem; } .en { font-weight: 600; }
.loesung { page-break-before: always; } .loesung td, .loesung p { font-size: 0.95rem; color: #444; }
@media print { body { margin: 0 auto; } }
</style></head><body>
<h1>Meine neuen Wörter</h1>
<p class="klein">Aus dem Gespräch mit ${esc(NAME)} am ${esc(datum)}</p>

<h2>1. Wortliste</h2>
<table><thead><tr><th>English</th><th>Deutsch</th></tr></thead><tbody>
${w.map((x) => `<tr><td class="en" lang="en">${esc(x.en)}</td><td>${esc(x.de)}</td></tr>`).join("\n")}
</tbody></table>
<p class="klein">Tipp: Decke eine Spalte mit einem Blatt ab und sag die Wörter laut.</p>`;

  if (w.length >= 2) {
    html += `
<h2>2. Verbinde: Was passt zusammen?</h2>
<table class="paare"><tbody>
${w.map((x, i) => `<tr><td class="en" lang="en">${i + 1}. ${esc(x.en)}</td><td>${buchstaben[i % 26]}) ${esc(rechts[i].de)}</td></tr>`).join("\n")}
</tbody></table>
<p>${w.map((_, i) => `${i + 1} – <span class="linie" style="min-width:2.5rem"></span>`).join("&nbsp;&nbsp; ")}</p>`;
  }

  html += `
<h2>${w.length >= 2 ? "3" : "2"}. Wie heißt das auf Englisch?</h2>
<table class="paare"><tbody>
${gemischt(w).map((x) => `<tr><td>${esc(x.de)}</td><td><span class="linie"></span></td></tr>`).join("\n")}
</tbody></table>`;

  if (salatWoerter.length) {
    html += `
<h2>${w.length >= 2 ? "4" : "3"}. Buchstabensalat</h2>
<p class="klein">Die Buchstaben sind durcheinander. Schreib das Wort richtig.</p>
<table class="paare"><tbody>
${salatWoerter.map((x) => `<tr><td lang="en"><code>${esc(salat(x.en))}</code></td><td>(${esc(x.de)})</td><td><span class="linie"></span></td></tr>`).join("\n")}
</tbody></table>`;
  }

  html += `
<div class="loesung"><h2>Lösungen</h2>`;
  if (w.length >= 2) {
    html += `<p><strong>Verbinde:</strong> ${w.map((_, i) => `${i + 1} – ${buchstaben[rechts.findIndex((r) => r.nr === i + 1) % 26]}`).join(", ")}</p>`;
  }
  html += `<p><strong>Englisch:</strong> ${w.map((x) => `${esc(x.de)} = ${esc(x.en)}`).join("; ")}</p></div>
</body></html>`;

  const blob = new Blob([html], { type: "text/html" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `woerter-${new Date().toISOString().slice(0, 10)}.html`;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}

document.getElementById("woerter-download").addEventListener("click", uebungsblatt);

async function starte() {
  setzeBeschaeftigt(true, `${NAME} kommt …`);
  try {
    const r = await post("api/start", {});
    if (r.ok) {
      const v = r.data.verlauf || [];
      zeigeWoerter(r.data.woerter);
      zeigeVerlauf(v.slice(0, -1));
      const letzte = v[v.length - 1];
      if (letzte) {
        if (letzte.wer === "kind") blaseKind(letzte.text);
        else blaseEmily(letzte.zeilen || [], r.data.ton);
      }
      if (r.data.ton && letzte) sprich(r.data.ton, (letzte.zeilen || []).length);
      setzeBeschaeftigt(false, "");
    } else if (!pruefeEnde(r)) {
      setzeBeschaeftigt(false, r.data.fehler || "Bitte gleich noch einmal laden.");
    }
  } catch (_) {
    setzeBeschaeftigt(false, "Keine Verbindung.");
  }
}

// ---------- Texteingabe ----------

form.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  if (beschaeftigt) return;
  const text = input.value.trim();
  if (!text) return;
  if (text.length > MAX) { hinweis.textContent = `Höchstens ${MAX} Zeichen.`; return; }
  stoppeWiedergabe();
  setzeBeschaeftigt(true, `${NAME} denkt nach …`);
  try {
    const r = await post("api/chat", { text });
    if (r.ok) {
      zeigeAntwort(r.data);
      input.value = "";
      aktualisiereZaehler();
      setzeBeschaeftigt(false, "");
    } else if (!pruefeEnde(r)) {
      setzeBeschaeftigt(false, r.data.fehler || "Das hat nicht geklappt.");
      if (r.status === 409) await starte();
    }
  } catch (_) {
    setzeBeschaeftigt(false, "Keine Verbindung.");
  }
  input.focus();
});

input.addEventListener("input", aktualisiereZaehler);

// ---------- Spracheingabe (gedrückt halten) ----------

const messung = { start: 0 };
let stream = null;
let recorder = null;
let teile = [];
let aufnahmeStart = 0;
let maxTimer = 0;
let freigabeTimer = 0;

function audioTyp() {
  const typen = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/mp4", "audio/webm"];
  return typen.find((t) => window.MediaRecorder && MediaRecorder.isTypeSupported(t)) || "";
}

async function mikrofon() {
  if (stream) return stream;
  stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
  });
  return stream;
}

function gibMikrofonFrei() {
  // Release the microphone after a minute without speaking.
  clearTimeout(freigabeTimer);
  freigabeTimer = setTimeout(() => {
    if (stream && !recorder) { stream.getTracks().forEach((t) => t.stop()); stream = null; }
  }, 60000);
}

async function aufnahmeStarten() {
  if (beschaeftigt || recorder || beendet) return;
  if (!navigator.mediaDevices || !window.MediaRecorder) {
    hinweis.textContent = `Dieses Gerät kann hier nicht aufnehmen. Schreib ${NAME} doch.`;
    return;
  }
  stoppeWiedergabe();
  let s;
  const hatteMikro = !!stream;
  try {
    s = await mikrofon();
  } catch (_) {
    hinweis.textContent = "Das Mikrofon ist nicht erlaubt. Frag deine Eltern.";
    return;
  }
  if (!hatteMikro && !tasteGedrueckt) {
    // First use: the permission prompt interrupted the press.
    hinweis.textContent = "Das Mikrofon ist bereit. Halte die Taste gedrückt und sprich.";
    gibMikrofonFrei();
    return;
  }
  const typ = audioTyp();
  recorder = new MediaRecorder(s, typ ? { mimeType: typ } : undefined);
  teile = [];
  recorder.ondataavailable = (e) => { if (e.data && e.data.size) teile.push(e.data); };
  recorder.onstop = sendeAufnahme;
  recorder.start();
  aufnahmeStart = performance.now();
  sprechtaste.classList.add("aktiv");
  sprechtaste.textContent = "Ich höre zu … loslassen zum Senden";
  hinweis.textContent = `${NAME} hört zu …`;
  maxTimer = setTimeout(aufnahmeBeenden, MAX_SEKUNDEN * 1000 - 300);
}

function aufnahmeBeenden() {
  clearTimeout(maxTimer);
  if (recorder && recorder.state === "recording") recorder.stop();
}

async function sendeAufnahme() {
  const typ = (recorder && recorder.mimeType) || "audio/webm";
  const dauer = performance.now() - aufnahmeStart;
  recorder = null;
  sprechtaste.classList.remove("aktiv");
  sprechtaste.textContent = "Gedrückt halten zum Sprechen";
  gibMikrofonFrei();
  const blob = new Blob(teile, { type: typ });
  teile = [];
  if (dauer < 400 || blob.size === 0) {
    hinweis.textContent = "Halte die Taste beim Sprechen gedrückt.";
    return;
  }
  messung.start = performance.now();
  setzeBeschaeftigt(true, `${NAME} denkt nach …`);
  try {
    const r = await fetch("api/sprache", {
      method: "POST",
      headers: { "Content-Type": typ.split(";")[0] },
      credentials: "same-origin",
      body: blob,
    });
    let data = {};
    try { data = await r.json(); } catch (_) { /* ignore */ }
    if (r.ok) {
      zeigeAntwort(data);
      setzeBeschaeftigt(false, "");
    } else if (!pruefeEnde({ status: r.status, data })) {
      messung.start = 0;
      setzeBeschaeftigt(false, data.fehler || "Das hat nicht geklappt.");
      if (r.status === 409) await starte();
    }
  } catch (_) {
    messung.start = 0;
    setzeBeschaeftigt(false, "Keine Verbindung.");
  }
}

let tasteGedrueckt = false;

function druecken(ev) {
  if (ev) ev.preventDefault();
  tasteGedrueckt = true;
  aufnahmeStarten();
}

function loslassen() {
  tasteGedrueckt = false;
  aufnahmeBeenden();
}

sprechtaste.addEventListener("pointerdown", (ev) => {
  sprechtaste.setPointerCapture(ev.pointerId);
  druecken(ev);
});
sprechtaste.addEventListener("pointerup", loslassen);
sprechtaste.addEventListener("pointercancel", loslassen);
sprechtaste.addEventListener("contextmenu", (ev) => ev.preventDefault());

// Space bar = talk button, except while typing in the text field.
document.addEventListener("keydown", (ev) => {
  if (ev.code !== "Space" || ev.repeat || document.activeElement === input) return;
  if (document.activeElement && document.activeElement.tagName === "BUTTON" && document.activeElement !== sprechtaste) return;
  druecken(ev);
});
document.addEventListener("keyup", (ev) => {
  if (ev.code !== "Space" || document.activeElement === input) return;
  ev.preventDefault();
  loslassen();
});

// ---------- Start ----------

function setzeName(name, geschlecht) {
  NAME = name || "Emily";
  // Picture by gender: girl (Emily) or boy (Aaron). Also the tab icon.
  const bild = geschlecht === "junge" ? "static/aaron.svg" : "static/emily.svg";
  document.querySelectorAll(".emily-bild").forEach((img) => { img.src = bild; });
  document.querySelector('link[rel="icon"]').href = bild;
  document.getElementById("text-label").textContent = `Nachricht an ${NAME}`;
  document.title = NAME;
  document.getElementById("name").textContent = NAME;
  document.getElementById("ki-hinweis").textContent = `${NAME} ist eine KI, kein echter Mensch.`;
  document.querySelectorAll(".emily-bild").forEach((img) => { img.alt = `Gezeichnete Figur ${NAME}`; });
  input.placeholder = `Schreib ${NAME} …`;
  document.getElementById("ende-name").textContent = NAME;
}

document.getElementById("demo-ende").addEventListener("click", async () => {
  await post("api/demo/ende", {});
  window.location.href = "eltern";
});

async function init() {
  aktualisiereZaehler();
  let st = {};
  try {
    const r = await fetch("api/status", { credentials: "same-origin" });
    st = await r.json();
  } catch (_) { /* defaults */ }
  setzeName(st.name, st.geschlecht);
  document.getElementById("demo-leiste").hidden = !st.demo;
  const gemerkt = sessionStorage.getItem("untertitel");
  setzeUntertitel(gemerkt === null ? st.untertitel !== false : gemerkt === "1");
  if (st.wortliste === false) {
    document.getElementById("woerter-box").hidden = true;
    document.body.classList.add("ohne-wortliste");
  }
  zeigeWoerter(st.woerter);
  if (st.ende) { zeigeEnde(); return; }
  setInterval(puls, 30000);
  document.addEventListener("visibilitychange", puls);
  await starte();
}

init();
