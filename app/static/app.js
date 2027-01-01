"use strict";
// Emily – voice and text chat (milestone 3: daily limit, name from the parents' area).
// All text is inserted with textContent: no HTML, no links.
// Audio is recorded in memory, sent once to the server and dropped.

let MAX = 600; // characters and seconds of one answer: from the server, by level and grade
let MAX_SEKUNDEN = 45;
const KURZ_SEKUNDEN = 30; // one word or one sentence
const GLEICH_SEKUNDEN = 15; // this long before the end a quiet hint
const verlauf = document.getElementById("verlauf");
const hinweis = document.getElementById("hinweis");
const form = document.getElementById("eingabe");
const input = document.getElementById("text");
const zaehler = document.getElementById("zaehler");
const senden = document.getElementById("senden");
const sprechtaste = document.getElementById("sprechtaste");
const untertitelKnopf = document.getElementById("untertitel");
let beschaeftigt = false;
let kartenAnsicht = false; // the map is shown: the talk button there chooses where to go
let abfrageAnsicht = false; // the Vokabel-Abfrage is shown: the talk button there answers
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
  return div;
}

// Quiet corrections under the child's sentence: never spoken, never in the way of the conversation.
function zeigeKorrektur(blase, fehler) {
  if (!fehler || !fehler.length) return;
  const box = document.createElement("div");
  box.className = "korrektur";
  for (const f of fehler) {
    const p = document.createElement("p");
    const alt = document.createElement("span");
    alt.className = "k-alt";
    alt.lang = "en-GB";
    alt.textContent = f.gesagt;
    const neu = document.createElement("strong");
    neu.lang = "en-GB";
    neu.textContent = f.besser;
    p.append(alt, " → ", neu);
    if (f.beispiel) {
      const auch = document.createElement("small");
      const satz = document.createElement("span");
      satz.lang = "en-GB";
      satz.textContent = f.beispiel;
      auch.append("Genauso: ", satz);
      p.append(auch);
    }
    box.append(p);
  }
  blase.append(box);
  nachUnten();
}

async function holeKorrektur(blase, n) {
  try {
    const r = await holen(`api/korrektur/${n}`);
    if (r.ok && blase.isConnected) zeigeKorrektur(blase, (await r.json()).fehler);
  } catch (_) { /* the conversation goes on without it */ }
}

// English words in Emily's bubbles can be tapped: every word of an EN line, and «marked» words in a
// DE line. A tap sends "Was heißt «word»?" as a normal message (see wortTippen).
const EN_WORT = /[A-Za-z][A-Za-z'’-]*[A-Za-z]/g;  // at least two letters, inner ' and - allowed
const MARKIERT = /«([^«»]{1,40})»/g;

function wortKnopf(wort, anzeige) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "wort";
  b.lang = "en-GB";
  b.textContent = anzeige;
  b.title = `Was heißt «${wort}»?`;
  b.addEventListener("click", () => wortTippen(wort));
  return b;
}

// Text with tappable parts: plain pieces as text nodes, matches as buttons (still no HTML).
function fuelleZeile(p, text, muster, wortAus, anzeigeAus) {
  let pos = 0;
  for (const m of text.matchAll(muster)) {
    if (m.index > pos) p.appendChild(document.createTextNode(text.slice(pos, m.index)));
    const wort = wortAus(m).trim();
    p.appendChild(wort ? wortKnopf(wort, anzeigeAus(m)) : document.createTextNode(m[0]));
    pos = m.index + m[0].length;
  }
  if (pos < text.length) p.appendChild(document.createTextNode(text.slice(pos)));
}

// One-time hint that words can be tapped; gone for good after the first tap (stored in this browser).
const TIPP_KEY = "emily-wort-tipp-gesehen";
function tippGesehen() {
  try { return localStorage.getItem(TIPP_KEY) === "1"; } catch (_) { return true; }
}

function blaseEmily(zeilen, tonId) {
  const div = document.createElement("div");
  div.className = "blase emily";
  for (const z of zeilen) {
    const p = document.createElement("p");
    p.className = z.lang === "de" ? "de" : "en";
    p.lang = z.lang === "de" ? "de" : "en-GB";
    const text = String(z.text || "");
    if (z.lang === "de") fuelleZeile(p, text, MARKIERT, (m) => m[1], (m) => m[0]);
    else fuelleZeile(p, text, EN_WORT, (m) => m[0].replace(/’/g, "'"), (m) => m[0]);
    div.appendChild(p);
  }
  if (!tippGesehen() && !document.querySelector(".wort-tipp") && div.querySelector("button.wort")) {
    const t = document.createElement("p");
    t.className = "wort-tipp";
    t.textContent = "Tipp: Tippe auf ein englisches Wort, dann erklärt " + NAME + " es dir.";
    div.appendChild(t);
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
    if (e.wer === "kind") zeigeKorrektur(blaseKind(e.text), e.korrektur);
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

// The parents' default applies. Only a tap on the button is remembered for this tab, and only for the same
// child and the same default: if the parents change the default, it applies again.
let untertitelKey = "untertitel";

function setzeUntertitel(an) {
  document.body.classList.toggle("ohne-untertitel", !an);
  untertitelKnopf.setAttribute("aria-pressed", an ? "true" : "false");
  untertitelKnopf.textContent = an ? "Untertitel: an" : "Untertitel: aus";
}
untertitelKnopf.addEventListener("click", () => {
  const an = document.body.classList.contains("ohne-untertitel");
  setzeUntertitel(an);
  sessionStorage.setItem(untertitelKey, an ? "1" : "0");
});

// ---------- Sprachausgabe ----------

const player = new Audio();
let wiedergabe = 0; // increases on every new playback; older ones stop

function stoppeWiedergabe() {
  wiedergabe += 1;
  player.pause();
}

async function ladeTon(adresse) {
  const r = await holen(adresse);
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

// The one playback loop of the page (conversation, map, Vokabelbuch, Vokabel-Abfrage): plays the sound
// files one after the other, fetches the next while one plays, and stops as soon as a newer playback starts.
async function spieleFolge(adressen) {
  stoppeWiedergabe();
  const meine = wiedergabe;
  const verwirf = (p) => p.then((url) => URL.revokeObjectURL(url), () => {});
  let naechste = adressen.length ? ladeTon(adressen[0]) : null;
  for (let n = 0; n < adressen.length; n += 1) {
    let url;
    try { url = await naechste; } catch (_) { return; }
    naechste = n + 1 < adressen.length ? ladeTon(adressen[n + 1]) : null;
    const weiter = meine === wiedergabe && await spiele(url).then(() => true, () => false);
    URL.revokeObjectURL(url);
    if (!weiter || meine !== wiedergabe) { if (naechste) verwirf(naechste); return; }
  }
}

function sprich(tonId, anzahl) {
  return spieleFolge(Array.from({ length: anzahl }, (_, n) => `api/ton/${tonId}/${n}`));
}

// ---------- Server ----------

// Every request of the page. If the server no longer knows which child is practising (409 with
// "profilwahl", e.g. the child was renamed away or deleted in the parents' area), the choice comes back.
async function holen(url, optionen = {}) {
  const r = await fetch(url, { credentials: "same-origin", ...optionen });
  if (r.status === 409) {
    let d = {};
    try { d = await r.clone().json(); } catch (_) { /* not ours */ }
    if (d.profilwahl) zeigeProfilwahl();
  }
  return r;
}

async function post(url, body) {
  const r = await holen(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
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
  document.getElementById("karte").hidden = true;
  document.getElementById("abschluss").hidden = true;
  saetzeAnsicht = false;
  abschlussOffen = null;
  zeigeEndeSeite();
}

// After the time is up the child may still practise words (that time does not count).
function zeigeEndeSeite() {
  abfrageAnsicht = false;
  for (const id of ["abfrage", "saetze", "zur-karte", "woerter-box"]) document.getElementById(id).hidden = true;
  document.getElementById("name").textContent = NAME;
  document.getElementById("ende").hidden = false;
  if (abschlussOffen === null) pruefeAbschluss();
}

// ---------- Abschluss: das Gespräch speichern oder verwerfen ----------
// The box stands on its own page after "Zur Karte", or on the end page when the time is up.

let mitSaetzen = false; // there are own sentences to practise
let abschlussOffen = null; // null: not asked yet (time is up), false: nothing to keep or already decided

function zeigeAbschlussBox(ort) {
  document.getElementById(ort).append(document.getElementById("abschluss-box"));
  document.getElementById("abschluss-status").textContent = "";
  document.getElementById("saetze-los").hidden = !mitSaetzen;
  document.querySelector("#mitschrift-verwerfen strong").textContent = "Gespräch verwerfen";
  document.querySelector("#mitschrift-verwerfen span").textContent = "Dann ist der Text weg. Was du gelernt hast, bleibt.";
  abschlussOffen = true;
}

async function pruefeAbschluss() {
  abschlussOffen = false;
  const st = await holeStatus();
  if (!st.mitschrift || st.demo) return;
  mitSaetzen = Boolean(st.saetze);
  zeigeAbschlussBox("ende-abschluss");
  document.getElementById("ende-abschluss").hidden = false;
}

function zeigeAbschluss() {
  ansicht("abschluss");
  zeigeAbschlussBox("abschluss");
}

async function speichereMitschrift() {
  const zeile = document.getElementById("abschluss-status");
  const knopf = document.getElementById("mitschrift-speichern");
  knopf.disabled = true;
  zeile.textContent = "Einen Moment …";
  try {
    const r = await holen("api/mitschrift", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: "{}",
    });
    if (r.status === 404) {
      zeile.textContent = "Das Gespräch ist nicht mehr da. Nach einer Pause wird es gelöscht.";
    } else if (!r.ok || r.headers.get("content-type") !== "application/pdf") {
      zeile.textContent = "Das hat nicht geklappt. Versuch es gleich nochmal.";
    } else {
      ladeHerunter(await r.blob(), "gespraech");
      zeile.textContent = "Gespeichert. Du findest die Datei bei deinen Downloads.";
      document.querySelector("#mitschrift-verwerfen strong").textContent = "Fertig";
      document.querySelector("#mitschrift-verwerfen span").textContent = "Hier wird der Text gelöscht, deine Datei bleibt.";
    }
  } catch (_) {
    zeile.textContent = "Keine Verbindung.";
  }
  knopf.disabled = false;
}

// Ends the session: the server throws the conversation away.
async function beendeGespraech() {
  const r = await post("api/sitzung/ende", {});
  if (!r.ok) throw new Error(String(r.status));
  abschlussOffen = false;
  woerter = [];
  zeigeWoerter([]);
  verlauf.replaceChildren();
  hinweis.textContent = "";
}

document.getElementById("mitschrift-speichern").addEventListener("click", speichereMitschrift);
document.getElementById("mitschrift-verwerfen").addEventListener("click", async () => {
  try {
    await beendeGespraech();
  } catch (_) {  // never pretend that it is gone
    document.getElementById("abschluss-status").textContent = "Keine Verbindung. Versuch es gleich nochmal.";
    return;
  }
  if (beendet) document.getElementById("ende-abschluss").hidden = true;
  else await ladeKarte();
});

// ---------- Meine Sätze von heute ----------
// Own sentences of the conversation: the child tries first, then the suggestion stands next to it. The attempts are
// compared by the server, not by the model. This time does not count.

let saetzeAnsicht = false;
let saetze = [];
let satzNr = 0;
let satzWartet = false;
let satzFertig = false; // the suggestion of this sentence is shown
const saetzeTaste = document.getElementById("saetze-taste");
const saetzeStatus = (t) => { document.getElementById("saetze-status").textContent = t; };

function saetzeSperren(an) {
  satzWartet = an;
  for (const id of ["saetze-taste", "saetze-pruefen", "saetze-zeigen"]) document.getElementById(id).disabled = an;
}

function satzZeile(titel, teile, klasse) {
  const p = document.createElement("p");
  p.className = `saetze-zeile ${klasse || ""}`;
  const t = document.createElement("small");
  t.textContent = titel;
  const satz = document.createElement("span");
  satz.lang = "en-GB";
  fuelleTeile(satz, teile);
  p.append(t, satz);
  return p;
}

// Words with a mark where they differ; plain text is one part.
function fuelleTeile(ziel, teile) {
  ziel.replaceChildren();
  teile.forEach((t, i) => {
    if (i) ziel.append(" ");
    const w = document.createElement(t.neu ? "mark" : "span");
    w.textContent = t.text;
    ziel.append(w);
  });
}

function saetzeErgebnis(...knoten) {
  document.getElementById("saetze-ergebnis").replaceChildren(...knoten);
}

function saetzeText(text, klasse) {
  const p = document.createElement("p");
  p.className = klasse || "";
  p.textContent = text;
  return p;
}

function zeigeSatz() {
  const da = satzNr < saetze.length;
  satzFertig = false;
  document.getElementById("saetze-satz").hidden = !da;
  document.getElementById("saetze-ueben").hidden = !da;
  document.getElementById("saetze-weiter").hidden = true;
  document.getElementById("saetze-text").value = "";
  document.getElementById("saetze-nr").textContent = da ? `Satz ${satzNr + 1} von ${saetze.length}` : "";
  saetzeErgebnis();
  saetzeStatus("");
  if (da) fuelleTeile(document.getElementById("saetze-gesagt"), [{ text: saetze[satzNr].gesagt }]);
}

async function saetzeStarten() {
  stoppeWiedergabe();
  ansicht("saetze");
  saetze = [];
  satzNr = 0;
  zeigeSatz();
  saetzeSperren(true);
  saetzeStatus(`${NAME} sucht ein paar Sätze aus …`);
  let r;
  try { r = await post("api/saetze/start", {}); } catch (_) { saetzeStatus("Keine Verbindung."); return; }
  if (!saetzeAnsicht) return;  // went back meanwhile
  if (!r.ok) { saetzeStatus(r.data.fehler || "Das hat nicht geklappt."); return; }
  saetze = r.data.saetze;
  zeigeSatz();
  saetzeSperren(false);
  if (!saetze.length) saetzeErgebnis(saetzeText("Heute habe ich keinen Satz gefunden, den du üben musst.", "saetze-frage"));
}

function zeigeVorschlag(d, text, eigener) {
  satzFertig = true;
  fuelleTeile(document.getElementById("saetze-gesagt"), d.gesagt);
  document.getElementById("saetze-ueben").hidden = true;
  const hoeren = document.createElement("button");
  hoeren.type = "button";
  hoeren.className = "klein-knopf";
  hoeren.textContent = "🔊 Anhören";
  const nr = satzNr;
  hoeren.addEventListener("click", () => spieleFolge([`api/saetze/ton?nr=${nr}`]));
  const knoten = [saetzeText(text, "saetze-frage")];
  if (eigener) knoten.push(satzZeile("Dein Versuch", [{ text: eigener }]));
  knoten.push(satzZeile("Vorschlag", d.besser, "vorschlag"), hoeren);
  if (d.ergebnis !== "richtig") {
    knoten.push(saetzeText("Oft gibt es mehrere richtige Sätze, und auch die App kann sich irren.", "saetze-leise"));
  }
  saetzeErgebnis(...knoten);
  const weiter = document.getElementById("saetze-weiter");
  weiter.textContent = satzNr + 1 < saetze.length ? "Nächster Satz" : "Fertig";
  weiter.hidden = false;
}

function zeigeVersuch(d, text) {
  if (d.ergebnis === "schutz") {  // not a sentence but a worry: a fixed answer, nothing is kept
    document.getElementById("saetze-text").value = "";
    saetzeErgebnis(...d.zeilen.map((z) => saetzeText(z, "saetze-hilfe")));
  } else if (d.ergebnis === "gleich") {
    fuelleTeile(document.getElementById("saetze-gesagt"), d.gesagt);
    saetzeErgebnis(saetzeText("Das ist noch derselbe Satz. Schau ihn dir noch einmal genau an.", "saetze-frage"));
  } else if (d.ergebnis === "richtig") {
    zeigeVorschlag(d, "Genau so!");
  } else {
    zeigeVorschlag(d, "Vergleiche: Was ist anders?", text);
  }
}

async function satzAnfrage(anfrage, danach) {
  if (satzWartet || satzFertig) return;
  const nr = satzNr;
  saetzeSperren(true);
  saetzeStatus("Einen Moment …");
  try {
    const r = await anfrage(nr);
    const d = await r.json();
    if (!saetzeAnsicht || nr !== satzNr) return;
    saetzeStatus(r.ok ? "" : d.fehler || "Das hat nicht geklappt.");
    if (r.ok) danach(d);
  } catch (_) {
    saetzeStatus("Keine Verbindung.");
  } finally {
    saetzeSperren(false);
  }
}

const satzPost = (url, body) => holen(url, {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});

function sendeSatz(blob, typ) {
  return satzAnfrage((nr) => holen(`api/saetze/sprache?nr=${nr}`, {
    method: "POST", headers: { "Content-Type": typ.split(";")[0] }, body: blob,
  }), (d) => {
    if (d.ergebnis === "gleich") saetzeStatus(`Gehört: „${d.gehoert}“`);
    zeigeVersuch(d, d.gehoert);
  });
}

function saetzeZurueck() {
  if (recorder) return;
  stoppeWiedergabe();
  saetzeAnsicht = false;
  if (beendet) zeigeEndeSeite();
  else zeigeAbschluss();
}

document.getElementById("saetze-los").addEventListener("click", saetzeStarten);
document.getElementById("saetze-zurueck").addEventListener("click", saetzeZurueck);
document.getElementById("saetze-zeigen").addEventListener("click", () => {
  satzAnfrage((nr) => satzPost("api/saetze/vorschlag", { nr }), (d) => zeigeVorschlag(d, "So geht es besser:"));
});
document.getElementById("saetze-form").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const text = document.getElementById("saetze-text").value.trim();
  if (text) satzAnfrage((nr) => satzPost("api/saetze/text", { nr, text }), (d) => zeigeVersuch(d, text));
});
document.getElementById("saetze-weiter").addEventListener("click", () => {
  stoppeWiedergabe();
  satzNr += 1;
  if (satzNr < saetze.length) zeigeSatz();
  else saetzeZurueck();
});

function pruefeEnde(r) {
  if (r.status === 403 && r.data && r.data.ende) { zeigeEnde(); return true; }
  return false;
}

async function puls() {
  if (recorder || beschaeftigt) return;  // never end in the middle of an answer
  if (beendet || abschlussOffen || abfrageAnsicht || kartenAnsicht || document.visibilityState !== "visible") return;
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
  const meine = blaseKind(data.gesendet);
  if (data.korrektur) holeKorrektur(meine, data.korrektur);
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
    const plus = document.createElement("td");
    const b = document.createElement("button");
    b.type = "button";
    b.className = "vb-plus";
    b.textContent = "+";
    b.title = "Ins Vokabelbuch";
    b.setAttribute("aria-label", `${w.en} ins Vokabelbuch`);
    b.addEventListener("click", async () => {
      try {
        const r = await post("api/vokabelbuch/aufnehmen", { en: w.en, de: w.de });
        if (r.ok) { b.textContent = "✓"; b.disabled = true; b.title = "Steht im Vokabelbuch"; }
      } catch (_) { /* no connection: nothing happens */ }
    });
    const hoeren = document.createElement("button");
    hoeren.type = "button";
    hoeren.className = "vb-plus";
    hoeren.textContent = "🔊";
    hoeren.title = "Anhören";
    hoeren.setAttribute("aria-label", `${w.en} anhören`);
    hoeren.addEventListener("click", () => hoereWort(w.en));
    plus.append(hoeren, b);
    tr.append(en, de, plus);
    tbody.appendChild(tr);
  }
  const leer = woerter.length === 0;
  document.getElementById("woerter-leer").hidden = !leer;
  document.getElementById("woerter-tabelle").hidden = leer;
  document.getElementById("woerter-download").hidden = leer;
}

// Worksheet as a PDF: the server makes it from the session's word list (nothing is stored).
async function uebungsblatt() {
  let r;
  try {
    r = await holen("api/uebungsblatt");
  } catch {
    hinweis.textContent = "Das Übungsblatt ging gerade nicht. Versuch es gleich nochmal.";
    return;
  }
  if (!r.ok || r.headers.get("content-type") !== "application/pdf") {
    // Typically after a restart of the app: the session and its word list are gone.
    hinweis.textContent = "Das Übungsblatt ging nicht. Lade die Seite neu.";
    return;
  }
  ladeHerunter(await r.blob(), "woerter");
}

function ladeHerunter(blob, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${name}-${new Date().toISOString().slice(0, 10)}.pdf`;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}

document.getElementById("woerter-download").addEventListener("click", uebungsblatt);

async function starte(wahl) {
  setzeBeschaeftigt(true, `${NAME} kommt …`);
  try {
    const r = await post("api/start", wahl || {});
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

// Sends a text message; true if Emily answered. Locked while Emily answers; the server keeps its rate limit.
async function sendeText(text) {
  stoppeWiedergabe();
  setzeBeschaeftigt(true, `${NAME} denkt nach …`);
  try {
    const r = await post("api/chat", { text });
    if (r.ok) {
      zeigeAntwort(r.data);
      setzeBeschaeftigt(false, "");
      return true;
    }
    if (!pruefeEnde(r)) {
      setzeBeschaeftigt(false, r.data.fehler || "Das hat nicht geklappt.");
      if (r.status === 409) await starte();
    }
  } catch (_) {
    setzeBeschaeftigt(false, "Keine Verbindung.");
  }
  return false;
}

form.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  if (beschaeftigt) return;
  const text = input.value.trim();
  if (!text) return;
  if (text.length > MAX) { hinweis.textContent = `Höchstens ${MAX} Zeichen.`; return; }
  if (await sendeText(text)) {
    input.value = "";
    aktualisiereZaehler();
  }
  input.focus();
});

// A tapped word is asked like a typed question, so Emily explains it and it lands in the word list.
async function wortTippen(wort) {
  if (beschaeftigt || beendet) return;
  try { localStorage.setItem(TIPP_KEY, "1"); } catch (_) { /* private mode: hint stays */ }
  document.querySelectorAll(".wort-tipp").forEach((t) => t.remove());
  await sendeText(`Was heißt «${wort}»?`);
}

input.addEventListener("input", aktualisiereZaehler);

// ---------- Spracheingabe (gedrückt halten) ----------

const messung = { start: 0 };
const karteTaste = document.getElementById("karte-taste");
const abfrageTaste = document.getElementById("abfrage-taste");
const kleiderTaste = document.getElementById("kleider-taste");
// The label of each button (its nodes), put back after the recording.
const TASTEN_TEXT = new Map([sprechtaste, karteTaste, abfrageTaste, kleiderTaste, saetzeTaste].map((t) => [t, [...t.childNodes]]));
let aktiveTaste = sprechtaste;

// Status line under the button in use (the map never shows the figure's name).
function status(text) {
  if (aktiveTaste.classList.contains("vb-mikro")) {  // a word of the Vokabelbuch: its own line
    const zeile = aktiveTaste.closest("li").querySelector(".vb-status");
    if (zeile) zeile.textContent = text;
    return;
  }
  document.getElementById(aktiveTaste === karteTaste ? "karte-status"
    : aktiveTaste === kleiderTaste ? "kleider-status"
    : aktiveTaste === saetzeTaste ? "saetze-status"
    : aktiveTaste === abfrageTaste ? "abfrage-status" : "hinweis").textContent = text;
}

let stream = null;
let recorder = null;
let teile = [];
let aufnahmeStart = 0;
let maxTimer = 0;
let gleichTimer = 0;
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
  if (beschaeftigt || recorder || (beendet && !abfrageAnsicht && !saetzeAnsicht && aktiveTaste !== kleiderTaste)) return;
  if (!navigator.mediaDevices || !window.MediaRecorder) {
    status(aktiveTaste === karteTaste ? "Dieses Gerät kann hier nicht aufnehmen. Tippe auf eine Station."
      : aktiveTaste === sprechtaste ? `Dieses Gerät kann hier nicht aufnehmen. Schreib ${NAME} doch.`
      : "Dieses Gerät kann hier nicht aufnehmen.");
    return;
  }
  stoppeWiedergabe();
  let s;
  const hatteMikro = !!stream;
  try {
    s = await mikrofon();
  } catch (_) {
    status("Das Mikrofon ist nicht erlaubt. Frag deine Eltern.");
    return;
  }
  if (!hatteMikro && !tasteGedrueckt) {
    // First use: the permission prompt interrupted the press.
    status("Das Mikrofon ist bereit. Halte die Taste gedrückt und sprich.");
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
  aktiveTaste.classList.add("aktiv");
  const wortTaste = aktiveTaste.classList.contains("vb-mikro") || aktiveTaste === abfrageTaste;
  aktiveTaste.textContent = wortTaste ? "Ich höre zu …" : "Ich höre zu … loslassen zum Senden";
  status(wortTaste ? "Sag das Wort und lass dann los." : [karteTaste, kleiderTaste, saetzeTaste].includes(aktiveTaste) ? "Ich höre zu …" : `${NAME} hört zu …`);
  const sekunden = aktiveTaste === sprechtaste ? MAX_SEKUNDEN : KURZ_SEKUNDEN;
  maxTimer = setTimeout(aufnahmeBeenden, sekunden * 1000 - 300);
  if (aktiveTaste === sprechtaste) {
    gleichTimer = setTimeout(() => status("Komm langsam zum Schluss. Was du gesagt hast, kommt auf jeden Fall an."),
      (sekunden - GLEICH_SEKUNDEN) * 1000);
  }
}

function aufnahmeBeenden() {
  clearTimeout(maxTimer);
  clearTimeout(gleichTimer);
  if (recorder && recorder.state === "recording") recorder.stop();
}

async function sendeAufnahme() {
  const typ = (recorder && recorder.mimeType) || "audio/webm";
  const dauer = performance.now() - aufnahmeStart;
  recorder = null;
  aktiveTaste.classList.remove("aktiv");
  aktiveTaste.replaceChildren(...(TASTEN_TEXT.get(aktiveTaste) || [aktiveTaste.dataset.text]));
  gibMikrofonFrei();
  const blob = new Blob(teile, { type: typ });
  teile = [];
  if (dauer < 400 || blob.size === 0) {
    status("Halte die Taste beim Sprechen gedrückt.");
    return;
  }
  if (aktiveTaste === karteTaste) { await sendeKarte(blob, typ); return; }
  if (aktiveTaste.classList.contains("vb-mikro")) { await sendeVokabel(aktiveTaste, blob, typ); return; }
  if (aktiveTaste === abfrageTaste) { await sendeAbfrage(blob, typ); return; }
  if (aktiveTaste === saetzeTaste) { await sendeSatz(blob, typ); return; }
  if (aktiveTaste === kleiderTaste) { await sendeKleidung(blob, typ); return; }
  messung.start = performance.now();
  setzeBeschaeftigt(true, `${NAME} denkt nach …`);
  try {
    const senden = () => holen("api/sprache", {
      method: "POST",
      headers: { "Content-Type": typ.split(";")[0] },
      credentials: "same-origin",
      body: blob,
    });
    let r = await senden();
    // Not ready yet: nothing reached the figure, so a long answer is sent once more instead of being lost.
    if ((r.status === 429 || r.status === 503) && performance.now() - messung.start < 20000) {
      await new Promise((ok) => setTimeout(ok, 2500));
      r = await senden();
    }
    let data = {};
    try { data = await r.json(); } catch (_) { /* ignore */ }
    if (r.ok) {
      zeigeAntwort(data);
      setzeBeschaeftigt(false, data.gekuerzt ? `Das war sehr lang. ${NAME} hat den Anfang bis zum letzten ganzen Satz bekommen.` : "");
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

function druecken(ev, taste) {
  if (ev) ev.preventDefault();
  if (recorder) return;
  const neu = taste || (saetzeAnsicht ? saetzeTaste : abfrageAnsicht ? abfrageTaste : kartenAnsicht ? karteTaste : sprechtaste);
  if (neu === abfrageTaste && (abfWartet || !abf)) return;
  if (neu === saetzeTaste && (satzWartet || satzFertig || !saetze.length)) return;
  aktiveTaste = neu;
  tasteGedrueckt = true;
  aufnahmeStarten();
}

function loslassen() {
  tasteGedrueckt = false;
  aufnahmeBeenden();
}

for (const taste of [sprechtaste, karteTaste, abfrageTaste, kleiderTaste, saetzeTaste]) {
  taste.addEventListener("pointerdown", (ev) => {
    taste.setPointerCapture(ev.pointerId);
    druecken(ev, taste);
  });
  taste.addEventListener("pointerup", loslassen);
  taste.addEventListener("pointercancel", loslassen);
  taste.addEventListener("contextmenu", (ev) => ev.preventDefault());
}

// Space bar = talk button, except while typing in the text field.
document.addEventListener("keydown", (ev) => {
  if (mein.open) return;  // „Mein Bereich“ lies above the conversation
  if (ev.code !== "Space" || ev.repeat || (document.activeElement && document.activeElement.tagName === "INPUT")) return;
  const fokus = document.activeElement;
  if (fokus && (fokus.tagName === "BUTTON" || fokus.tagName === "SUMMARY") && !TASTEN_TEXT.has(fokus)) return;
  druecken(ev);
});
document.addEventListener("keyup", (ev) => {
  if (mein.open || ev.code !== "Space" || (document.activeElement && document.activeElement.tagName === "INPUT")) return;
  ev.preventDefault();
  loslassen();
});

// ---------- Mein Bereich (opened with the own avatar) ----------

const mein = document.getElementById("mein");
const ichKnopf = document.getElementById("ich");

// The chosen picture, or the first letter of the name. Decoration: the name stands next to it or in the label.
function avatarBild(kind) {
  if (!kind.bild) {
    const s = document.createElement("span");
    s.className = "avatar avatar-buchstabe";
    s.setAttribute("aria-hidden", "true");
    s.textContent = kind.name.slice(0, 1).toUpperCase();
    return s;
  }
  const img = document.createElement("img");
  img.className = "avatar";
  img.src = `static/bilder/${kind.bild}`;
  img.alt = "";
  if (!kind.kleidung || !kind.kleidung.length) return img;
  // What the avatar wears lies on top of it: same drawing area, cut to the same circle.
  const s = document.createElement("span");
  s.className = "avatar avatar-angezogen";
  s.append(...[kind.bild, ...kind.kleidung].map((b) => {
    const i = document.createElement("img");
    i.src = `static/bilder/${b}`;
    i.alt = "";
    return i;
  }));
  return s;
}

function zeigeIch(kind) {
  ichKnopf.replaceChildren(avatarBild(kind));
  ichKnopf.setAttribute("aria-label", `Mein Bereich: ${kind.name}`);
  ichKnopf.title = "Mein Bereich";
  ichKnopf.hidden = false;
}

function zeigeAvatare(d) {
  const bilder = [{ id: null, name: "Mein Buchstabe" }, ...d.avatare];
  document.getElementById("mein-avatare").replaceChildren(...bilder.map((a) => {
    const li = document.createElement("li");
    const b = document.createElement("button");
    b.type = "button";
    b.setAttribute("aria-label", a.name);
    b.setAttribute("aria-pressed", String(a.id === d.avatar));
    b.append(avatarBild({ name: d.name, bild: a.bild }));
    b.addEventListener("click", () => waehleAvatar(a.id, a.name));
    li.append(b);
    return li;
  }));
}

async function oeffneMein() {
  stoppeWiedergabe();
  let r;
  try {
    const antwort = await holen("api/mein");
    r = { ok: antwort.ok, data: await antwort.json() };
  } catch (_) { r = { ok: false, data: {} }; }
  const status = document.getElementById("mein-status");
  status.textContent = r.ok ? "" : r.data.fehler || "Das hat nicht geklappt.";
  document.getElementById("mein-titel").textContent = r.ok ? `Hallo ${r.data.name}!` : "Mein Bereich";
  if (r.ok) { zeigeAvatare(r.data); zeigeSchrank(r.data); sagtKleidung(""); zeigePin(r.data.pin); }
  if (!mein.open && profilwahl.hidden) mein.showModal();
}

async function waehleAvatar(id, name) {
  const r = await post("api/mein/avatar", { avatar: id });
  document.getElementById("mein-status").textContent = r.ok ? "Gespeichert." : r.data.fehler || "Das hat nicht geklappt.";
  if (!r.ok) return;
  zeigeIch(r.data);
  zeigeAvatare(r.data);
  zeigeSchrank(r.data);
  sagtKleidung("");
  document.querySelector(`#mein-avatare button[aria-label="${name}"]`).focus();  // the list was drawn again
}

// The wardrobe: the child says in English what it would like to wear ("I'd like the red hat."). Recognition and
// fixed rules only, no Claude. A tap on a piece speaks the sentence; taking off is one tap.
const AUSSCHNITT = { hut: "10,0,100,55", brille: "25,40,70,52", schal: "25,80,70,44" };

function zeigeSchrank(d) {
  const s = d.schrank;
  document.getElementById("kleider").hidden = !s.offen;
  document.getElementById("kleider-leise").textContent = s.offen
    ? "Sag auf Englisch, was du anziehen möchtest. Tippe auf ein Teil, dann hörst du den Satz."
    : "Such dir oben ein Bild aus, dann kannst du es anziehen.";
  if (!s.offen) return;
  document.getElementById("kleider-bild").replaceChildren(avatarBild(d));
  document.getElementById("kleider-teile").replaceChildren(...s.teile.map((t) => {
    const li = document.createElement("li");
    const b = document.createElement("button");
    b.type = "button";
    b.className = "kleid";
    b.title = "Satz anhören";
    const img = document.createElement("img");
    img.src = `static/bilder/${t.bild}#svgView(viewBox(${AUSSCHNITT[t.platz]}))`;
    img.alt = "";
    const name = document.createElement("span");
    name.lang = "en";
    name.textContent = t.name;
    b.append(img, name);
    b.addEventListener("click", () => {
      sagtKleidung("", t.wunsch);
      spieleFolge([`api/mein/kleidung/ton?teil=${t.id}`]);
    });
    li.append(b);
    if (s.an[t.platz] === t.id) {
      li.className = "an";
      const aus = document.createElement("button");
      aus.type = "button";
      aus.className = "klein-knopf";
      aus.textContent = "Ausziehen";
      aus.setAttribute("aria-label", `Ausziehen: ${t.name}`);
      aus.addEventListener("click", () => zieheAus(t.platz));
      li.append(aus);
    }
    return li;
  }));
}

// The English answer, and the whole sentence to try next time.
function sagtKleidung(satz, tipp, gehoert) {
  const zeilen = [];
  const zeile = (klasse, text, lang) => {
    const p = document.createElement("p");
    p.className = klasse;
    p.textContent = text;
    if (lang) p.lang = lang;
    zeilen.push(p);
  };
  if (satz) zeile("kleider-satz", satz, "en");
  if (tipp) { zeile("pin-leise", satz ? "So klingt der ganze Satz:" : "Sag es so:"); zeile("kleider-tipp", tipp, "en"); }
  if (gehoert) zeile("pin-leise", `Gehört: „${gehoert}“`);
  document.getElementById("kleider-sagt").replaceChildren(...zeilen);
}

function kleidungAntwort(r) {
  document.getElementById("kleider-status").textContent = r.ok ? "" : r.data.fehler || "Das hat nicht geklappt.";
  if (!r.ok) return;
  zeigeIch(r.data.mein);
  zeigeAvatare(r.data.mein);
  zeigeSchrank(r.data.mein);
  sagtKleidung(r.data.satz, r.data.tipp, r.data.gehoert);
}

async function sendeKleidung(blob, typ) {
  status("Einen Moment …");
  kleiderTaste.disabled = true;
  let r;
  try {
    const antwort = await holen("api/mein/kleidung/sprache", {
      method: "POST", headers: { "Content-Type": typ.split(";")[0] }, credentials: "same-origin", body: blob,
    });
    r = { ok: antwort.ok, data: await antwort.json() };
  } catch (_) { r = { ok: false, data: { fehler: "Keine Verbindung." } }; }
  kleiderTaste.disabled = false;
  kleidungAntwort(r);
}

async function zieheAus(platz) {
  const r = await post("api/mein/kleidung/aus", { platz });
  if (!r.ok) { kleidungAntwort(r); return; }
  kleidungAntwort({ ok: true, data: { mein: r.data, satz: "" } });
  document.getElementById("kleider-text").focus({ preventScroll: true });
}

document.getElementById("kleider-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const feld = document.getElementById("kleider-text");
  const text = feld.value.trim();
  if (!text) return;
  const r = await post("api/mein/kleidung/text", { text });
  if (r.ok) feld.value = "";
  kleidungAntwort(r);
});

// The own PIN: optional, 4 digits, set by the child. The parents can only reset it.
const PIN_OK = /^[0-9]{4}$/;
const pinForm = document.getElementById("pin-form");
let pinDa = false;
let pinEntfernen = false;

function zeigePin(da) {
  pinDa = da;
  pinForm.hidden = true;
  pinForm.reset();
  document.getElementById("pin-fehler").textContent = "";
  document.getElementById("pin-wahl").hidden = false;
  document.getElementById("pin-text").textContent = da
    ? "Du hast eine PIN. Nur wer sie kennt, kommt in deinen Bereich."
    : "Mit einer PIN kommt niemand anderes in deinen Bereich. Du musst keine haben. Deine Eltern können sie zurücksetzen und sehen weiter, was du lernst.";
  document.getElementById("pin-aendern").textContent = da ? "PIN ändern" : "PIN anlegen";
  document.getElementById("pin-weg").hidden = !da;
}

function oeffnePinForm(entfernen) {
  pinEntfernen = entfernen;
  pinForm.reset();
  document.getElementById("mein-status").textContent = "";
  document.getElementById("pin-fehler").textContent = "";
  document.getElementById("pin-text").textContent = entfernen ? "Danach ist dein Bereich ohne PIN offen." : "Denk dir 4 Ziffern aus, die nur du kennst.";
  document.getElementById("pin-wahl").hidden = true;
  document.getElementById("pin-alt-zeile").hidden = !pinDa;
  document.querySelectorAll(".pin-neu-zeile").forEach((z) => { z.hidden = entfernen; });
  document.getElementById("pin-speichern").textContent = entfernen ? "PIN entfernen" : "Speichern";
  pinForm.hidden = false;
  pinForm.scrollIntoView({ block: "nearest" });
  document.getElementById(pinDa ? "pin-alt" : "pin-neu").focus();
}

async function speicherePin(ev) {
  ev.preventDefault();
  const meldung = document.getElementById("pin-fehler");
  const [alt, neu, neu2] = ["pin-alt", "pin-neu", "pin-neu2"].map((id) => document.getElementById(id));
  const fehler = (text, feld) => { meldung.textContent = text; feld.focus(); feld.select(); };
  if (pinDa && !PIN_OK.test(alt.value)) { fehler("Gib zuerst deine bisherige PIN ein.", alt); return; }
  if (!pinEntfernen && !PIN_OK.test(neu.value)) { fehler("Deine PIN braucht genau 4 Ziffern.", neu); return; }
  if (!pinEntfernen && neu.value !== neu2.value) { fehler("Die beiden neuen PINs sind nicht gleich.", neu2); return; }
  const r = await post("api/mein/pin", { alt: pinDa ? alt.value : null, neu: pinEntfernen ? null : neu.value });
  if (!r.ok) {
    fehler(r.data.fehler || "Das hat nicht geklappt.", pinDa ? alt : neu);
    return;
  }
  zeigePin(r.data.pin);
  zeigeAbmelden(r.data.name, r.data.pin);
  document.getElementById("mein-status").textContent = r.data.pin ? "Deine PIN ist gespeichert. Merk sie dir gut!" : "Du hast keine PIN mehr.";
  document.getElementById("pin-aendern").focus();
}

document.getElementById("pin-aendern").addEventListener("click", () => oeffnePinForm(false));
document.getElementById("pin-weg").addEventListener("click", () => oeffnePinForm(true));
document.getElementById("pin-abbrechen").addEventListener("click", () => {
  zeigePin(pinDa);
  document.getElementById("mein-status").textContent = "";
  document.getElementById("pin-aendern").focus();
});
pinForm.addEventListener("submit", speicherePin);
document.querySelectorAll(".pin-feld").forEach((f) => f.addEventListener("input", () => {
  const ziffern = f.value.replace(/[^0-9]/g, "");
  if (ziffern !== f.value) f.value = ziffern;
}));

ichKnopf.addEventListener("click", oeffneMein);
document.getElementById("mein-zu").addEventListener("click", () => mein.close());
mein.addEventListener("click", (ev) => { if (ev.target === mein) mein.close(); });  // tap beside it

// ---------- Start ----------

function setzeName(name, geschlecht) {
  NAME = name || "Emily";
  // Picture by gender: girl (Emily) or boy (Aaron). The tab icon is always the logo.
  const bild = geschlecht === "junge" ? "static/bilder/figur_portrait_aaron.svg" : "static/bilder/figur_portrait_emily.svg";
  document.querySelectorAll(".emily-bild").forEach((img) => { img.src = bild; });
  document.getElementById("text-label").textContent = `Nachricht an ${NAME}`;
  document.title = NAME;
  document.getElementById("name").textContent = NAME;
  document.getElementById("ki-hinweis").textContent = `${NAME} ist eine KI, kein echter Mensch.`;
  document.querySelectorAll(".emily-bild").forEach((img) => { img.alt = `Gezeichnete Figur ${NAME}`; });
  input.placeholder = `Schreib ${NAME} …`;
  zeigeSicherTipp();
  // Shown instead of the subtitles (style.css); the name only has letters, spaces and hyphens.
  document.documentElement.style.setProperty("--spricht", JSON.stringify(`🔊 ${NAME} spricht`));
}

// Once per browser: a quiet note that the page "So bleibst du sicher" exists. Gone after "Lesen" or "Schon gelesen";
// nothing is sent or counted.
const SICHER_KEY = "emily-sicher-gesehen";
function zeigeSicherTipp() {
  let gesehen = true;
  try { gesehen = localStorage.getItem(SICHER_KEY) === "1"; } catch (_) { /* private mode: no note */ }
  const tipp = document.getElementById("sicher-tipp");
  if (gesehen) { tipp.hidden = true; return; }
  document.getElementById("sicher-tipp-text").textContent = `Lies kurz, wie du mit ${NAME} sicher bleibst.`;
  tipp.hidden = false;
}
function sicherTippWeg() {
  try { localStorage.setItem(SICHER_KEY, "1"); } catch (_) { /* private mode */ }
  document.getElementById("sicher-tipp").hidden = true;
}
document.getElementById("sicher-tipp-lesen").addEventListener("click", sicherTippWeg);
document.getElementById("sicher-tipp-ok").addEventListener("click", sicherTippWeg);

// ---------- Reisekarte ----------
// The start page: the stage of the grade with its stations. The figure's name appears nowhere on the map
// (there are several characters); it only shows learning content.

const karte = document.getElementById("karte");
const gespraech = document.getElementById("gespraech");
const woerterBox = document.getElementById("woerter-box");
const zurKarte = document.getElementById("zur-karte");
let mitWortliste = true;

// modus: "karte", "gespraech" or "abfrage" (Vokabel-Abfrage)
function ansicht(modus) {
  const aufKarte = modus === "karte";
  kartenAnsicht = aufKarte;
  abfrageAnsicht = modus === "abfrage";
  saetzeAnsicht = modus === "saetze";
  karte.hidden = !aufKarte;
  gespraech.hidden = modus !== "gespraech";
  document.getElementById("abfrage").hidden = !abfrageAnsicht;
  document.getElementById("ende").hidden = true;
  document.getElementById("abschluss").hidden = modus !== "abschluss";
  document.getElementById("saetze").hidden = !saetzeAnsicht;
  zurKarte.textContent = beendet ? "Fertig" : "Zur Karte";
  woerterBox.hidden = modus !== "gespraech" || !mitWortliste;
  zurKarte.hidden = aufKarte || modus === "abschluss" || saetzeAnsicht || document.body.classList.contains("demo");
  untertitelKnopf.hidden = modus !== "gespraech";
  document.getElementById("ki-hinweis").hidden = modus !== "gespraech";  // only the conversation is AI
  const titel = aufKarte ? "Reisekarte" : abfrageAnsicht ? "Vokabel-Abfrage" : modus === "abschluss" ? "Geschafft" : saetzeAnsicht ? "Meine Sätze" : NAME;
  document.getElementById("name").textContent = titel;
  document.title = titel;
}

function station(s) {
  const li = document.createElement("li");
  li.className = `station ${s.status}`;
  if (s.check) li.classList.add("check");
  const punkt = document.createElement("span");
  punkt.className = "punkt";
  punkt.textContent = s.status === "erledigt" ? "✓" : s.check ? "⚑" : String(s.nr + 1);
  punkt.setAttribute("aria-hidden", "true");
  const ziel = document.createElement(s.waehlbar ? "button" : "div");
  ziel.className = "ziel";
  const titel = document.createElement("span");
  titel.textContent = s.titel;
  const zusatz = document.createElement("small");
  if (s.einordnung) {
    // Station 0: a short talk at the start of the stage; the child never hears about levels or tests.
    zusatz.textContent = s.status === "aktuell" ? "Wir reden kurz, bevor die Etappe losgeht."
      : "Noch einmal zum Start reden";
  } else if (s.check) {
    // The look back on the whole stage: no numbers or rows for the child (no pressure).
    zusatz.textContent = s.status === "aktuell"
      ? (s.bestanden ? "Geschafft! Nach dieser Einheit geht die Reise weiter."
        : "Wir schauen zurück auf die ganze Etappe. Was noch nicht klappt, kommt einfach wieder.")
      : s.status === "erledigt" ? "Geschafft" : "Nach der letzten Station schauen wir zurück";
  } else {
    // A repetition is only marked: the journey stays at the current station (it stays clickable).
    zusatz.textContent = s.wiederholung ? "Wiederholung, hier geht es los"
      : s.status === "aktuell" ? "Hier geht es weiter"
      : s.status === "erledigt" ? "Noch einmal üben"
      : s.nach_start ? "Nach dem Startpunkt geht es hier weiter" : "Kommt noch";
  }
  if (s.ort) zusatz.textContent = `${s.ort.name} · ${zusatz.textContent}`;
  // "comes later" is shown by the dashed, grey look; only screen readers get the words
  if (zusatz.textContent === "Kommt noch") zusatz.className = "unsichtbar";
  ziel.append(titel, zusatz);
  if (s.waehlbar) {
    ziel.type = "button";
    ziel.addEventListener("click", () => losgehen({ station: s.nr }));
  }
  li.append(punkt, ziel);
  return li;
}

async function ladeKarte() {
  ansicht("karte");
  let d;
  try {
    const r = await holen("api/karte", { credentials: "same-origin" });
    d = await r.json();
  } catch (_) {
    document.getElementById("rueckblick").textContent = "Keine Verbindung.";
    return;
  }
  const e = d.etappe;
  document.getElementById("etappe-nr").textContent = e.reise || e.klasse === 5 ? `Etappe ${e.klasse}` : `Klasse ${e.klasse}`;
  document.getElementById("etappe-titel").textContent = e.titel;
  document.getElementById("etappe-weg").textContent = e.reise ? `Leiningerland → ${e.ziel}` : "";
  const extra = document.getElementById("etappe-extra");
  const extraText = [d.extratour ? "Extratour: Du spielst diese Etappe auf einer höheren Stufe." : "",
    d.vorsprung ? "Du reist der Schule ein Jahr voraus." : ""].filter(Boolean).join(" ");
  extra.textContent = extraText;
  extra.hidden = !extraText;
  const an = document.getElementById("angekommen");
  an.hidden = !d.angekommen;
  an.textContent = d.angekommen ? `Geschafft: ${d.angekommen.von}! Deine Reise geht weiter. Neues Ziel: ${d.angekommen.nach}.` : "";
  const liste = document.getElementById("stationen");
  liste.replaceChildren(...d.stationen.map(station));
  zeigeKartenbild(d);
  zeigeFrueher(d.frueher || []);
  document.getElementById("karte-aus").hidden = d.lehrplan;
  const rb = d.rueckblick || {};
  const teile = [];
  if (rb.zuletzt) teile.push(`Zuletzt geübt: ${rb.zuletzt}.`);
  if (rb.woerter) teile.push(`Wörter in deiner Sammlung: ${rb.woerter}.`);
  document.getElementById("rueckblick").textContent = teile.join(" ");
  document.getElementById("vokabel-box").hidden = !d.vokabeln;  // many words waiting
  // The greeting is only spoken: the button on top asks the same, the box says the same.
  zeigeKartenSatz(["begruessung", "vokabeln"].includes(d.satz) ? [] : d.zeilen || []);
  const aktuell = liste.querySelector(".station.aktuell");
  // with a drawn map the current stop is on the map; otherwise bring it into view in the list
  karte.scrollTop = 0;
  if (aktuell && !d.vokabeln && !d.bild) aktuell.scrollIntoView({ block: "nearest" });
  ladeVokabelbuch();
  ladeListen();
  sprichKarte(d.satz, (d.zeilen || []).length); // may stay silent until the first tap (autoplay rules)
}

// The drawn map of the stage: a hand-drawn picture with one place per station, the route between them and
// the same choices as the list (which stays for screen readers and small screens). No numbers but the stops.
const SVG_NS = "http://www.w3.org/2000/svg";
function svgEl(name, attrs = {}) {
  const el = document.createElementNS(SVG_NS, name);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  return el;
}

function zeigeKartenbild(d) {
  const fig = document.getElementById("kartenbild");
  const svg = document.getElementById("kartenbild-svg");
  const unterwegs = d.stationen.filter((s) => s.ort);
  if (!d.bild || !unterwegs.length) { fig.hidden = true; svg.replaceChildren(); return; }
  fig.hidden = false;
  const { breite, hoehe, datei } = d.bild;
  svg.setAttribute("viewBox", `0 0 ${breite} ${hoehe}`);
  const teile = [svgEl("image", { href: `static/bilder/${datei}`, x: 0, y: 0, width: breite, height: hoehe })];
  const punkte = unterwegs.map((s) => `${s.ort.x},${s.ort.y}`);
  teile.push(svgEl("polyline", { points: punkte.join(" "), class: "kb-weg" }));
  const bis = unterwegs.findIndex((s) => s.status === "aktuell");
  const geschafft = bis < 0 ? (unterwegs.every((s) => s.status === "erledigt") ? unterwegs.length : 0) : bis + 1;
  if (geschafft > 1) {
    // the route walked so far: a red road with a black outline, drawn as two lines
    const gegangen = punkte.slice(0, geschafft).join(" ");
    teile.push(svgEl("polyline", { points: gegangen, class: "kb-weg gegangen-rand" }));
    teile.push(svgEl("polyline", { points: gegangen, class: "kb-weg gegangen" }));
  }
  const versatz = { r: [16, 4, "start"], l: [-16, 4, "end"], o: [0, -15, "middle"], u: [0, 23, "middle"] };
  for (const s of unterwegs) {
    const g = svgEl("g", { class: `kb-punkt ${s.status}${s.check ? " check" : ""}${s.waehlbar ? " waehlbar" : ""}` });
    g.append(svgEl("circle", { cx: s.ort.x, cy: s.ort.y, r: s.status === "aktuell" ? 13 : 10 }));
    const zeichen = svgEl("text", { x: s.ort.x, y: s.ort.y + 4, class: "kb-zeichen" });
    zeichen.textContent = s.status === "erledigt" ? "✓" : s.check ? "⚑" : String(s.nr + 1);
    const [dx, dy, anker] = versatz[s.ort.schrift] || versatz.r;
    const name = svgEl("text", { x: s.ort.x + dx, y: s.ort.y + dy, "text-anchor": anker, class: "kb-name" });
    name.textContent = s.ort.name;
    g.append(zeichen, name);
    if (s.waehlbar) g.addEventListener("click", () => losgehen({ station: s.nr }));
    teile.push(g);
  }
  svg.replaceChildren(...teile);
  const hier = unterwegs.find((s) => s.status === "aktuell");
  document.getElementById("kartenbild-ort").textContent = hier
    ? [`Du bist in ${hier.ort.name}.`, hier.ort.text].filter(Boolean).join(" ") : "";
}

// Earlier stages: folded away; each station can be played once more, the journey stays where it is.
function zeigeFrueher(etappen) {
  const box = document.getElementById("frueher-liste");
  box.replaceChildren(...etappen.map((e) => {
    const d = document.createElement("details");
    const s = document.createElement("summary");
    s.textContent = `Etappe ${e.klasse}: ${e.titel}`;
    const ul = document.createElement("ul");
    ul.className = "frueher-stationen";
    for (const st of e.stationen) {
      const li = document.createElement("li");
      const b = document.createElement("button");
      b.type = "button";
      b.className = "klein-knopf";
      b.textContent = st.titel;
      b.addEventListener("click", () => losgehen({ station: st.nr, etappe: e.klasse }));
      li.appendChild(b);
      ul.appendChild(li);
    }
    d.append(s, ul);
    return d;
  }));
  document.getElementById("frueher").hidden = etappen.length === 0;
}

// Listen to one word and say it: the English voice speaks it, the speech recognition checks it (no Claude).
// A friendly fixed sentence comes back; no points, and the word's progress does not change.
function wortUeben(en) {
  const hoeren = document.createElement("button");
  hoeren.type = "button"; hoeren.className = "klein-knopf vb-hoeren"; hoeren.textContent = "🔊";
  hoeren.title = "Anhören"; hoeren.setAttribute("aria-label", `${en} anhören`);
  hoeren.addEventListener("click", () => hoereWort(en));
  const mikro = document.createElement("button");
  mikro.type = "button"; mikro.className = "klein-knopf vb-mikro"; mikro.textContent = "🎤 nachsprechen";
  mikro.dataset.text = mikro.textContent; mikro.dataset.wort = en;
  mikro.title = "Gedrückt halten und das Wort sagen";
  mikro.addEventListener("pointerdown", (ev) => { mikro.setPointerCapture(ev.pointerId); druecken(ev, mikro); });
  mikro.addEventListener("pointerup", loslassen);
  mikro.addEventListener("pointercancel", loslassen);
  mikro.addEventListener("contextmenu", (ev) => ev.preventDefault());
  const zeile = document.createElement("small");
  zeile.className = "vb-status"; zeile.setAttribute("role", "status");
  return [hoeren, mikro, zeile];
}

function hoereWort(en) {
  return spieleFolge([`api/vokabel/ton?en=${encodeURIComponent(en)}`]);
}

async function sendeVokabel(taste, blob, typ) {
  status("Einen Moment …");
  taste.disabled = true;
  let r, data = {};
  try {
    r = await holen(`api/vokabel/sprechen?en=${encodeURIComponent(taste.dataset.wort)}`, {
      method: "POST", headers: { "Content-Type": typ.split(";")[0] }, credentials: "same-origin", body: blob,
    });
    try { data = await r.json(); } catch (_) { /* ignore */ }
  } catch (_) {
    taste.disabled = false;
    status("Keine Verbindung.");
    return;
  }
  taste.disabled = false;
  if (!r.ok) {
    if (data.ende) { zeigeEnde(); return; }
    status(data.fehler || "Das hat nicht geklappt.");
    return;
  }
  status(data.gut || data.tipp ? data.satz : `${data.satz} (Ich habe „${data.gehoert}“ gehört.)`);
}

// "Mein Vokabelbuch": words the child asked about. Plain list: no points, no counts (no pressure).
function vokabelEintrag(w, sicher) {
  const li = document.createElement("li");
  const en = document.createElement("span");
  en.className = "vb-en"; en.lang = "en-GB"; en.textContent = w.en;
  const de = document.createElement("span");
  de.className = "vb-de"; de.textContent = w.de;
  li.append(en, de, ...wortUeben(w.en));
  if (sicher) {
    for (const [text, was] of [["wieder üben", "aufnehmen"], ["von der Liste nehmen", "entfernen"]]) {
      const b = document.createElement("button");
      b.type = "button"; b.className = "klein-knopf"; b.textContent = text;
      b.addEventListener("click", async () => {
        try {
          const r = await post(`api/vokabelbuch/${was}`, { en: w.en });
          if (r.ok) zeigeVokabelbuch(r.data);
        } catch (_) { /* no connection */ }
      });
      li.appendChild(b);
    }
  }
  return li;
}

function zeigeVokabelbuch(vb) {
  const n = vb.ueben.length + vb.sicher.length;
  document.getElementById("vb-zahl").textContent = n ? `(${n})` : "";
  document.getElementById("vb-leer").hidden = n > 0;
  document.getElementById("vb-ueben-titel").hidden = !vb.ueben.length;
  document.getElementById("vb-sicher-titel").hidden = !vb.sicher.length;
  document.getElementById("vb-ueben").replaceChildren(...vb.ueben.map((w) => vokabelEintrag(w, false)));
  document.getElementById("vb-sicher").replaceChildren(...vb.sicher.map((w) => vokabelEintrag(w, true)));
}

async function ladeVokabelbuch() {
  try {
    const r = await holen("api/vokabelbuch", { credentials: "same-origin" });
    if (r.ok) zeigeVokabelbuch(await r.json());
  } catch (_) { /* the map works without it */ }
}

// ---------- Sprechen auf der Karte ----------
// Fixed sentences and speech recognition only, no Claude: the child says "weiter", a number, a station or
// "freies Training". Audio cannot start before the first tap on some devices; the page is clear without it.

function zeigeKartenSatz(zeilen) {
  const box = document.getElementById("karte-sagt");
  box.replaceChildren(...zeilen.map((z) => {
    const p = document.createElement("p");
    p.className = z.lang;
    p.lang = z.lang === "en" ? "en-GB" : "de";
    p.textContent = z.text;
    return p;
  }));
}

function sprichKarte(satz, anzahl) {
  return spieleFolge(Array.from({ length: anzahl }, (_, n) => `api/karte/ton/${satz}/${n}`));
}

async function sendeKarte(blob, typ) {
  status("Einen Moment …");
  karteTaste.disabled = true;
  let r, data = {};
  try {
    r = await holen("api/karte/sprache", {
      method: "POST", headers: { "Content-Type": typ.split(";")[0] }, credentials: "same-origin", body: blob,
    });
    try { data = await r.json(); } catch (_) { /* ignore */ }
  } catch (_) {
    karteTaste.disabled = false;
    status("Keine Verbindung.");
    return;
  }
  karteTaste.disabled = false;
  if (!r.ok) {
    if (data.ende) { zeigeEnde(); return; }
    status(data.fehler || "Das hat nicht geklappt.");
    return;
  }
  status(data.gehoert ? `Gehört: „${data.gehoert}“` : "");
  zeigeKartenSatz(data.zeilen || []);
  await sprichKarte(data.satz, (data.zeilen || []).length);
  if (data.wahl && kartenAnsicht) await losgehen(data.wahl);
}

async function losgehen(wahl) {
  if (wahl.abfrage) { await abfrageStarten(); return; }
  stoppeWiedergabe();
  document.getElementById("karte-status").textContent = "";
  ansicht("gespraech");
  verlauf.replaceChildren();
  await starte(wahl);
}

document.getElementById("frei").addEventListener("click", () => losgehen({ frei: true }));

// ---------- Vokabel-Abfrage ----------
// The German voice says a word, the child says (or types) it in English, the figure answers in English with
// the word: praise, or the right word. Speech recognition only, no Claude. No points, no counter.

const abfVerlauf = document.getElementById("abfrage-verlauf");
let abf = null;  // {id, frage: {nr, de}}
let abfWartet = false;
let abfTippGesehen = false;

function abfStatus(text) { document.getElementById("abfrage-status").textContent = text; }

function abfBlase(klasse, text, lang) {
  const div = document.createElement("div");
  div.className = `blase ${klasse}`;
  const p = document.createElement("p");
  p.lang = lang;
  p.textContent = text;
  div.appendChild(p);
  abfVerlauf.appendChild(div);
  requestAnimationFrame(() => { abfVerlauf.scrollTop = abfVerlauf.scrollHeight; });
  return div;
}

function abfSperren(an) {
  abfWartet = an;
  for (const id of ["abfrage-taste", "abfrage-weiss-nicht", "abfrage-pruefen", "abfrage-nochmal"]) {
    document.getElementById(id).disabled = an;
  }
}

// Speech of the round, one after the other: "einleitung", "frage" (German), "antwort", "ende" (English).
function sprichAbfrage(teile) {
  const id = encodeURIComponent(abf && abf.id);
  return spieleFolge(teile.map((was) => `api/abfrage/ton?id=${id}&was=${was}`));
}

// Tapping a single word puts it into the Vokabelbuch: every word of the figure's sentence, and the German word
// once it has been answered. The child's own answer stays plain text.
function abfWortKnopf(text, en) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "wort";
  b.textContent = text;
  b.title = "Ins Vokabelbuch";
  const id = abf && abf.id;
  b.addEventListener("click", async () => {
    let r, data = {};
    try {
      r = await holen(`api/abfrage/merken?id=${encodeURIComponent(id)}`, {
        method: "POST", headers: { "Content-Type": "application/json" }, credentials: "same-origin",
        body: JSON.stringify({ en }),
      });
      data = await r.json();
    } catch (_) { abfStatus("Keine Verbindung."); return; }
    if (!r.ok) { abfStatus(data.fehler || "Das hat nicht geklappt."); return; }
    document.querySelectorAll(".abf-tipp").forEach((t) => t.remove());
    document.querySelectorAll("#abfrage-verlauf button.wort").forEach((w) => {
      if (w.textContent.toLowerCase() === text.toLowerCase()) w.classList.add("gemerkt");
    });
    b.classList.add("gemerkt");
    abfStatus("");
    // Once: the meaning under the bubble, and the word in the figure's English voice.
    const blase = b.closest(".blase");
    let zeile = blase.querySelector(".abf-uebersetzung");
    if (!zeile) {
      zeile = document.createElement("p");
      zeile.className = "abf-uebersetzung";
      blase.appendChild(zeile);
    }
    const en_ = document.createElement("span");
    en_.lang = "en-GB";
    en_.textContent = data.en;
    zeile.replaceChildren(en_, ` = ${data.de}`,
      data.neu ? " · jetzt in deinem Vokabelbuch" : " · steht schon in deinem Vokabelbuch");
    stoppeWiedergabe();
    hoereWort(data.en);
  });
  return b;
}

function abfAntippbar(blase, text, wort) {
  const p = blase.querySelector("p");
  const ziel = wort ? text.toLowerCase().lastIndexOf(wort.toLowerCase()) : -1;
  p.replaceChildren();
  const teil = (stueck) => {  // plain text with every English word as its own button
    let pos = 0;
    for (const m of stueck.matchAll(EN_WORT)) {
      if (m.index > pos) p.appendChild(document.createTextNode(stueck.slice(pos, m.index)));
      p.appendChild(abfWortKnopf(m[0], m[0].replace(/’/g, "'").toLowerCase()));
      pos = m.index + m[0].length;
    }
    if (pos < stueck.length) p.appendChild(document.createTextNode(stueck.slice(pos)));
  };
  if (ziel < 0) { teil(text); return; }
  // The asked word as one button, also when it has several parts ("ice cream").
  const zeige = text.slice(ziel, ziel + wort.length);
  teil(text.slice(0, ziel));
  p.appendChild(abfWortKnopf(zeige, abf.wortEn));
  teil(text.slice(ziel + wort.length));
}

function zeigeFrage() {
  abf.deBlase = abfBlase("abf-de", abf.frage.de, "de");
  const hilfe = [abf.frage.wortart, abf.frage.hinweis].filter(Boolean).join(", ");
  if (hilfe) {
    const p = document.createElement("p");
    p.className = "abf-hilfe";
    p.textContent = hilfe;
    abf.deBlase.appendChild(p);
  }
}

let abfWahl = {};  // {} = the child's own words, else {stufe, wortart, thema}; "Noch eine Runde" keeps it

async function abfrageStarten(auswahl = {}) {
  abfWahl = auswahl;
  stoppeWiedergabe();
  ansicht("abfrage");
  abfVerlauf.replaceChildren();
  document.getElementById("abfrage-ende").hidden = true;
  document.getElementById("abfrage-ueben").hidden = false;
  abf = null;
  abfSperren(true);
  abfStatus("Einen Moment …");
  let r;
  try { r = await post("api/abfrage/start", abfWahl); } catch (_) { abfStatus("Keine Verbindung."); return; }
  if (!r.ok) {
    if (pruefeEnde(r)) return;
    abfStatus(r.data.fehler || "Das hat nicht geklappt.");
    document.getElementById("abfrage-ueben").hidden = true;
    return;
  }
  abf = { id: r.data.id, frage: r.data.frage };
  abfBlase("abf-de abf-satz", r.data.einleitung, "de");
  zeigeFrage();
  abfSperren(false);
  abfStatus("");
  await sprichAbfrage(["einleitung", "frage"]);
}

function zeigeAbfrageSchritt(d) {
  if (d.gehoert) abfBlase("kind", d.gehoert, "en");
  else if (d.ergebnis === "weiss_nicht") abfBlase("kind", "Weiß ich nicht.", "de");
  const b = abfBlase("abf-emily", d.satz, "en-GB");
  if (d.ergebnis === "richtig" || d.ergebnis === "auch") b.classList.add("richtig");
  abf.wortEn = d.en;
  abfAntippbar(b, d.satz, d.form);
  if (abf.deBlase) {  // the German word, now answered: tapping it puts the pair into the Vokabelbuch
    const p = abf.deBlase.querySelector("p");
    p.replaceChildren(abfWortKnopf(abf.frage.de, d.en));
  }
  if (!document.querySelector(".abf-tipp") && !abfTippGesehen) {
    abfTippGesehen = true;
    const t = document.createElement("p");
    t.className = "wort-tipp abf-tipp";
    t.textContent = "Tipp: Tippe auf ein Wort, das du nicht kennst. Dann kommt es in dein Vokabelbuch.";
    b.appendChild(t);
  }
  if (d.fertig) {
    abfBlase("abf-emily", d.ende_satz, "en-GB");
    document.getElementById("abfrage-ueben").hidden = true;
    document.getElementById("abfrage-ende").hidden = false;
    abfStatus("");
    sprichAbfrage(["antwort", "ende"]);
    return;
  }
  abf.frage = d.frage;
  zeigeFrage();
  abfStatus("");
  sprichAbfrage(["antwort", "frage"]);
}

async function abfrageAntwort(antwort) {
  if (abfWartet || !abf) return null;
  abfSperren(true);
  abfStatus("Einen Moment …");
  let r, data = {};
  try {
    r = await antwort();
    try { data = await r.json(); } catch (_) { /* ignore */ }
  } catch (_) {
    abfSperren(false);
    abfStatus("Keine Verbindung.");
    return;
  }
  abfSperren(false);
  if (!r.ok) {
    if (pruefeEnde({ status: r.status, data })) return;
    abfStatus(data.fehler || "Das hat nicht geklappt.");
    if (r.status === 404) { document.getElementById("abfrage-ueben").hidden = true; document.getElementById("abfrage-ende").hidden = false; }
    return;
  }
  zeigeAbfrageSchritt(data);
}

function sendeAbfrage(blob, typ) {
  return abfrageAntwort(() => holen(`api/abfrage/antwort?id=${encodeURIComponent(abf.id)}`, {
    method: "POST", headers: { "Content-Type": typ.split(";")[0] }, credentials: "same-origin", body: blob,
  }));
}

function textAbfrage(body) {
  return abfrageAntwort(() => holen(`api/abfrage/text?id=${encodeURIComponent(abf.id)}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, credentials: "same-origin",
    body: JSON.stringify(body),
  }));
}

for (const id of ["abfrage-los", "karte-abfrage", "ende-abfrage"]) {
  document.getElementById(id).addEventListener("click", () => abfrageStarten());
}
document.getElementById("abfrage-weiter").addEventListener("click", () => abfrageStarten(abfWahl));

// ---------- Wortlisten üben: a level the parents switched on ----------

let listenStufen = [];

function zeigeListenWahl() {
  const s = listenStufen.find((x) => x.stufe === document.getElementById("listen-stufe").value);
  const was = document.getElementById("listen-was");
  was.replaceChildren(new Option("Alle Wörter", ""));
  const gruppe = (name, art, liste) => {
    if (!liste.length) return;
    const g = document.createElement("optgroup");
    g.label = name;
    g.append(...liste.map((x) => new Option(x.name, `${art}:${x.id}`)));
    was.appendChild(g);
  };
  gruppe("Wortart", "wortart", s ? s.wortarten : []);
  gruppe("Thema", "thema", (s ? s.themen : []).map((t) => ({ id: t, name: t })));
}

async function ladeListen() {
  let zaehler;
  try {
    const r = await holen("api/abfrage/auswahl", { credentials: "same-origin" });
    if (!r.ok) return;
    ({ stufen: listenStufen, zaehler } = await r.json());
  } catch (_) { return; /* the map works without it */ }
  const wahl = document.getElementById("listen-stufe"), vorher = wahl.value;
  wahl.replaceChildren(...listenStufen.map((s) => new Option(s.stufe === "alle" ? "Alle Stufen" : s.stufe, s.stufe)));
  if (listenStufen.some((s) => s.stufe === vorher)) wahl.value = vorher;
  document.getElementById("listen").hidden = !listenStufen.length && !zaehler.length;
  document.getElementById("listen-form").hidden = !listenStufen.length;
  // Only if the parents switched it on: words the child can, never the size of the level.
  const ul = document.getElementById("listen-zaehler");
  ul.hidden = !zaehler.length;
  ul.replaceChildren(...zaehler.map((s) => {
    const li = document.createElement("li"), stufe = document.createElement("span"), text = document.createElement("span");
    stufe.className = "vb-en"; stufe.textContent = s.stufe;
    text.textContent = `${s.sitzt} ${s.sitzt === 1 ? "Wort" : "Wörter"} gekonnt, ${s.uebt} in Übung`;
    li.append(stufe, text);
    return li;
  }));
  zeigeListenWahl();
}

document.getElementById("listen-stufe").addEventListener("change", zeigeListenWahl);
document.getElementById("listen-form").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const [art, ...rest] = document.getElementById("listen-was").value.split(":");
  const auswahl = { stufe: document.getElementById("listen-stufe").value };
  if (art) auswahl[art] = rest.join(":");
  abfrageStarten(auswahl);
});
document.getElementById("abfrage-nochmal").addEventListener("click", () => { if (abf) sprichAbfrage(["frage"]); });
document.getElementById("abfrage-weiss-nicht").addEventListener("click", () => textAbfrage({ weiss_nicht: true }));
document.getElementById("abfrage-eingabe").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const feld = document.getElementById("abfrage-text");
  const text = feld.value.trim();
  if (!text) return;
  feld.value = "";
  textAbfrage({ text });
});

zurKarte.addEventListener("click", async () => {
  if (beschaeftigt) return;
  stoppeWiedergabe();
  if (abfrageAnsicht) {
    if (recorder) return;
    abf = null;
    if (beendet) { zeigeEndeSeite(); return; }
    await ladeKarte();
    return;
  }
  try {
    const r = await post("api/sitzung/abschluss", {});
    if (r.ok && r.data.mitschrift) { mitSaetzen = Boolean(r.data.saetze); zeigeAbschluss(); return; }
    await beendeGespraech();
  } catch (_) { /* the session also ends after a pause */ }
  await ladeKarte();
});

document.getElementById("demo-ende").addEventListener("click", async () => {
  await post("api/demo/ende", {});
  window.location.href = "eltern";
});

// ---------- Wer übt? ----------
// Nobody is chosen yet: the logo instead of a figure, because each child has its own.
function zeigeMarke() {
  const bild = document.getElementById("kopf-bild");
  bild.src = "static/bilder/marke_logo_emily.svg";
  bild.alt = "EMILY-Logo";
  document.getElementById("name").textContent = "EMILY";
  document.getElementById("ki-hinweis").textContent = "EMILY ist eine KI, kein echter Mensch.";
  document.title = "EMILY";
}

// With more than one child the page asks every time it is opened. The choice is a cookie of this
// browser; after choosing, the page loads again so that nothing of the previous child stays on screen.
const profilwahl = document.getElementById("profilwahl");
const wechseln = document.getElementById("wechseln");
const GEWAEHLT_KEY = "emily-kind-gewaehlt";

async function holeStatus() {
  try {
    const st = await (await holen("api/status")).json();
    if (st.max_sekunden) { MAX_SEKUNDEN = st.max_sekunden; MAX = st.max_zeichen; input.maxLength = MAX; aktualisiereZaehler(); }
    return st;
  } catch (_) { return {}; }
}

async function zeigeProfilwahl(st) {
  if (!profilwahl.hidden) return;
  profilwahl.hidden = false;  // first: the requests below may end up here again
  stoppeWiedergabe();
  if (mein.open) mein.close();
  for (const id of ["gespraech", "karte", "abfrage", "woerter-box", "ende", "abschluss", "saetze", "zur-karte"]) {
    document.getElementById(id).hidden = true;
  }
  untertitelKnopf.hidden = true;
  wechseln.hidden = true;
  ichKnopf.hidden = true;
  zeigeMarke();
  // From here on a child with a PIN has to enter it again, whoever opens this page.
  await post("api/kind/abmelden", {});
  st = st || await holeStatus();
  document.getElementById("profil-liste").replaceChildren(...(st.kinder || []).map((k) => {
    const li = document.createElement("li");
    const b = document.createElement("button");
    b.type = "button";
    b.append(avatarBild(k), k.name);
    if (k.pin) {
      const schloss = document.createElement("span");
      schloss.className = "schloss";
      schloss.textContent = "🔒";
      schloss.setAttribute("role", "img");
      schloss.setAttribute("aria-label", "mit PIN");
      b.append(schloss);
    }
    b.addEventListener("click", () => (k.pin ? zeigePinFrage(k) : waehleKind(k.id)));
    li.append(b);
    return li;
  }));
  zeigePinFrage(null);
}

// ---- the PIN of the child that was tapped ----
const pinFrage = document.getElementById("pin-frage");
const pinFeld = document.getElementById("pin-feld");
let pinKind = null;

function zeigePinFrage(k) {
  pinKind = k;
  pinFrage.hidden = !k;
  document.getElementById("profil-liste").hidden = Boolean(k);
  document.getElementById("profilwahl-titel").textContent = k ? `Hallo ${k.name}!` : "Wer übt heute?";
  document.getElementById("profil-status").textContent = "";
  pinFeld.value = "";
  if (!k) return;
  document.getElementById("pin-bild").replaceChildren(avatarBild(k));
  pinFeld.focus();
}

async function pruefePin() {
  if (!pinKind || pinFeld.disabled) return;
  if (!PIN_OK.test(pinFeld.value)) {
    document.getElementById("profil-status").textContent = "Deine PIN hat 4 Ziffern.";
    pinFeld.focus();
    return;
  }
  const k = pinKind;
  pinFeld.disabled = true;
  await waehleKind(k.id, pinFeld.value);
  pinFeld.disabled = false;
  pinFeld.value = "";
  if (pinKind === k) pinFeld.focus();
}

pinFrage.addEventListener("submit", (ev) => { ev.preventDefault(); pruefePin(); });
pinFeld.addEventListener("input", () => { if (PIN_OK.test(pinFeld.value)) pruefePin(); });  // the 4th digit: go
document.getElementById("pin-zurueck").addEventListener("click", () => {
  zeigePinFrage(null);
  document.querySelector("#profil-liste button")?.focus();
});

async function waehleKind(id, pin) {
  const r = await post("api/kind", pin ? { id, pin } : { id });
  if (!r.ok && r.data.pin && pin) {  // wrong PIN, or too many tries
    document.getElementById("profil-status").textContent = r.data.fehler;
    return;
  }
  if (!r.ok) {
    profilwahl.hidden = true;  // shown again with the current names
    await zeigeProfilwahl();
    document.getElementById("profil-status").textContent = r.data.fehler || "Das hat nicht geklappt.";
    return;
  }
  sessionStorage.setItem(GEWAEHLT_KEY, "1");
  window.location.reload();
}

wechseln.addEventListener("click", () => zeigeProfilwahl());

// With several children, or for an only child with a PIN: back to the choice (and to the PIN).
let mehrere = false;
function zeigeAbmelden(name, pin) {
  mitPin = Boolean(pin);
  wechseln.hidden = !mehrere && !pin;
  wechseln.textContent = mehrere ? `${name} · wechseln` : "Abmelden";
}

// ---- nobody there: a child with a PIN is closed after 10 minutes without a touch or a key ----
// Only real input counts, not the page's own requests. The conversation itself is kept by the server for a while.
const SPERRE_MS = 10 * 60 * 1000;
let mitPin = false;
let letzteEingabe = Date.now();

const niemandDa = () => mitPin && profilwahl.hidden && Date.now() - letzteEingabe >= SPERRE_MS;

async function sperre() {
  await zeigeProfilwahl();
  document.getElementById("profil-status").textContent = "Hier war eine Weile niemand. Wer übt weiter?";
}

function pruefeUntaetig() {
  const laeuft = beschaeftigt || tasteGedrueckt || (!player.paused && !player.ended);  // an answer, a recording, the voice
  if (niemandDa() && !laeuft) sperre();
}

for (const art of ["pointerdown", "keydown", "wheel", "touchmove"]) {
  document.addEventListener(art, (ev) => {
    if (niemandDa()) {  // e.g. the device slept: the first touch only closes, it must not press anything
      if (ev.cancelable) ev.preventDefault();
      ev.stopImmediatePropagation();
      sperre();
    }
    letzteEingabe = Date.now();
  }, { capture: true, passive: false });
}
setInterval(pruefeUntaetig, 15000);
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") pruefeUntaetig(); });

async function init() {
  aktualisiereZaehler();
  const st = await holeStatus();
  const kinder = st.kinder || [];
  const gerade = sessionStorage.getItem(GEWAEHLT_KEY) === "1";
  sessionStorage.removeItem(GEWAEHLT_KEY);
  const ich = kinder.find((k) => k.id === st.kind);
  if (!st.demo && ((kinder.length > 1 || ich?.pin) && !gerade || !ich)) {
    await zeigeProfilwahl(st);
    return;
  }
  setzeName(st.name, st.geschlecht);
  document.getElementById("demo-leiste").hidden = !st.demo;
  document.body.classList.toggle("demo", Boolean(st.demo));
  if (!st.demo && ich) {
    mehrere = kinder.length > 1;
    zeigeIch(ich);
    zeigeAbmelden(ich.name, ich.pin);
  }
  const standard = st.untertitel !== false;
  untertitelKey = `untertitel:${st.kind}:${standard ? 1 : 0}`;
  const gemerkt = sessionStorage.getItem(untertitelKey);
  setzeUntertitel(gemerkt === null ? standard : gemerkt === "1");
  if (st.wortliste === false) {
    mitWortliste = false;
    woerterBox.hidden = true;
    document.body.classList.add("ohne-wortliste");
  }
  zeigeWoerter(st.woerter);
  if (st.ende) { zeigeEnde(); return; }
  setInterval(puls, 30000);
  document.addEventListener("visibilitychange", puls);
  // A running conversation (reload) or a demo goes straight on; otherwise the map comes first.
  if (st.abschluss) {
    mitSaetzen = Boolean(st.saetze);
    zeigeAbschluss();
  } else if (st.demo || (st.verlauf && st.verlauf.length)) {
    ansicht("gespraech");
    await starte();
  } else {
    await ladeKarte();
  }
}

init();
