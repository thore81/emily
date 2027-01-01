"use strict";
// Parents' area. All text is inserted with textContent; nothing from the server is parsed as HTML.

const $ = (id) => document.getElementById(id);
const meldung = $("meldung");

// The child the parents look at. Every request of the parents' area carries it (?kind=<id>); the server
// ignores it where a setting belongs to the whole family. Remembered for this browser tab only.
const KIND_KEY = "emily-eltern-kind";
let aktivesKind = sessionStorage.getItem(KIND_KEY);
let kinder = [];

function mitKind(url) {
  if (!aktivesKind || !url.startsWith("api/eltern/") || /[?&]kind=/.test(url)) return url;
  return `${url}${url.includes("?") ? "&" : "?"}kind=${encodeURIComponent(aktivesKind)}`;
}

async function api(method, url, body, headers) {
  const opt = { method, credentials: "same-origin", headers: headers || {} };
  if (body !== undefined) {
    if (body instanceof Blob) opt.body = body;
    else { opt.body = JSON.stringify(body); opt.headers["Content-Type"] = "application/json"; }
  }
  const r = await fetch(mitKind(url), opt);
  let data = {};
  try { data = await r.json(); } catch (_) { /* no JSON */ }
  if (r.status === 401 && !url.endsWith("/login")) zeigeAnmeldung();
  return { ok: r.ok, status: r.status, data };
}

function melde(text, fehler) {
  meldung.textContent = text;
  meldung.classList.toggle("fehler", !!fehler);
  if (!fehler) setTimeout(() => { if (meldung.textContent === text) meldung.textContent = ""; }, 4000);
}

function fehlerText(r) {
  if (r.data && typeof r.data.fehler === "string") return r.data.fehler;
  if (r.status === 422) return "Bitte die Eingaben prüfen.";
  return "Das hat nicht geklappt.";
}

// ---------- Anmeldung ----------

const PANELE = ["einrichtung", "anmeldung", "zuruecksetzen", "code-anzeige", "bereich"];

function zeigePanel(id) {
  PANELE.forEach((p) => { $(p).hidden = p !== id; });
  $("kopf-nav").hidden = id !== "bereich";
}

function zeigeAnmeldung() {
  zeigePanel("anmeldung");
  $("pin").focus();
}

async function zeigeBereich() {
  zeigePanel("bereich");
  const st = await api("GET", "api/eltern/status");
  const ohneCode = !st.data.code_vorhanden;
  $("pin-hinweis").textContent = ohneCode
    ? "Es gibt noch keinen Wiederherstellungscode. Ändere die PIN einmal (sie darf auch gleich bleiben), dann bekommst du einen."
    : "Danach musst du dich auf allen Geräten neu anmelden.";
  $("pin-hinweis").classList.toggle("warnung", ohneCode);
  await ladeKinder();
  await zeigeReiter(aktiverReiter);
}

// Shows the recovery code once; "weiter" opens the parents' area.
function zeigeCode(code) {
  $("code-text").textContent = code;
  zeigePanel("code-anzeige");
}

$("code-drucken").addEventListener("click", () => window.print());
$("code-weiter").addEventListener("click", async () => {
  if (!window.confirm("Hast du den Code ausgedruckt oder abgeschrieben? Er wird nicht noch einmal angezeigt.")) return;
  $("code-text").textContent = "";
  await zeigeBereich();
});

function neuePin(feld1, feld2, fehlerFeld) {
  const a = $(feld1).value, b = $(feld2).value;
  if (!/^[0-9]{4,12}$/.test(a)) { $(fehlerFeld).textContent = "Die PIN muss aus 4 bis 12 Ziffern bestehen."; return null; }
  if (a !== b) { $(fehlerFeld).textContent = "Die beiden PINs stimmen nicht überein."; return null; }
  return a;
}

function leere(...ids) { ids.forEach((id) => { $(id).value = ""; }); }

$("login-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  $("login-fehler").textContent = "";
  const r = await api("POST", "api/eltern/login", { pin: $("pin").value });
  $("pin").value = "";
  if (r.ok) await zeigeBereich();
  else $("login-fehler").textContent = fehlerText(r);
});

$("einrichten-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  $("einrichten-fehler").textContent = "";
  const pin = neuePin("neu-pin1", "neu-pin2", "einrichten-fehler");
  if (pin === null) return;
  const r = await api("POST", "api/eltern/einrichten", { pin });
  leere("neu-pin1", "neu-pin2");
  if (r.ok) zeigeCode(r.data.code);
  else $("einrichten-fehler").textContent = fehlerText(r);
});

$("vergessen").addEventListener("click", async () => {
  const s = await api("GET", "api/eltern/status");
  $("kein-code").hidden = !!s.data.code_vorhanden;
  $("reset-form").hidden = !s.data.code_vorhanden;
  $("reset-fehler").textContent = "";
  zeigePanel("zuruecksetzen");
  if (s.data.code_vorhanden) $("reset-code").focus();
});

$("reset-abbrechen").addEventListener("click", () => { leere("reset-code", "reset-pin1", "reset-pin2"); zeigeAnmeldung(); });

$("reset-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  $("reset-fehler").textContent = "";
  const pin = neuePin("reset-pin1", "reset-pin2", "reset-fehler");
  if (pin === null) return;
  const r = await api("POST", "api/eltern/zuruecksetzen", { code: $("reset-code").value, pin });
  leere("reset-pin1", "reset-pin2");
  if (r.ok) { leere("reset-code"); zeigeCode(r.data.code); }
  else $("reset-fehler").textContent = fehlerText(r);
});

$("pin-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  $("pin-fehler").textContent = "";
  const neu = neuePin("pin-neu1", "pin-neu2", "pin-fehler");
  if (neu === null) return;
  const r = await api("POST", "api/eltern/pin", { alt: $("pin-alt").value, neu, neuer_code: $("pin-neuer-code").checked });
  leere("pin-alt", "pin-neu1", "pin-neu2");
  $("pin-neuer-code").checked = false;
  if (!r.ok) { $("pin-fehler").textContent = fehlerText(r); return; }
  if (r.data.code) zeigeCode(r.data.code);
  else melde("Die PIN ist geändert.");
});

$("abmelden").addEventListener("click", async () => {
  await api("POST", "api/eltern/logout", {});
  zeigeAnmeldung();
});

// ---------- Reiter ----------

// Three views: the Dashboard (child selection, the tabs of one child, the Lernweg on the side), Familie and
// Einstellungen (the technical side). The last two hold for the whole family and show nothing of a single child.
const laden = { uebersicht: ladeUebersicht, heute: ladeHeute, lernweg: ladeLernweg, woerter: ladeWoerter,
  schulstoff: ladeSchulstoff, figur: ladeCharakter, lernstand: ladeLernstand };
const ANSICHTEN = {
  familie: ["kinder", "wortlisten", "schutz", "sicherung", "pinwechsel"],
  einstellungen: ["sprachmodell", "spracherkennung", "system"],
};
const ALLE_KINDER = Object.values(ANSICHTEN).flat();
const ansichtVon = (reiter) => Object.keys(ANSICHTEN).find((a) => ANSICHTEN[a].includes(reiter)) || "dashboard";
ALLE_KINDER.forEach((r) => { laden[r] = ladeEinstellungen; });
laden.wortlisten = () => Promise.all([ladeWortlisten(), ladeEinstellungen()]);  // eltern-wortlisten.js
let aktiverReiter = "uebersicht";
// The tab each button in the header returns to.
const zuletzt = { dashboard: "uebersicht", familie: "kinder", einstellungen: "sprachmodell" };
let modellBereit = true;

async function zeigeReiter(ziel) {
  const ansicht = ansichtVon(ziel);
  // One load fills all tabs of Familie and Einstellungen: moving between them keeps what is typed but not saved yet.
  const geladen = ansicht !== "dashboard" && ziel !== aktiverReiter && ALLE_KINDER.includes(aktiverReiter);
  aktiverReiter = ziel;
  zuletzt[ansicht] = ziel;
  $("bereich").dataset.ansicht = ansicht;
  for (const a of Object.keys(zuletzt)) {
    const knopf = $(`${a}-knopf`);
    knopf.classList.toggle("aktiv", a === ansicht);
    if (a === ansicht) knopf.setAttribute("aria-current", "page"); else knopf.removeAttribute("aria-current");
  }
  document.querySelectorAll("[data-reiter]").forEach((k) => k.classList.toggle("aktiv", k.dataset.reiter === ziel));
  const reiterKnopf = document.querySelector(`[data-reiter="${ziel}"]`);
  reiterKnopf.closest(".reiter").querySelector(".menue-text").textContent = reiterKnopf.textContent;
  menueZu();
  document.querySelectorAll(".reiter-inhalt").forEach((s) => { s.hidden = s.id !== ziel; });
  meldung.textContent = "";
  zeigeModellHinweis();
  ladeSchluessel();  // on every tab: an empty credit balance must not stay unnoticed
  if (!geladen) await laden[ziel]();
  else if (ziel === "wortlisten") await ladeWortlisten();
  if (ansicht === "dashboard" && ziel !== "lernweg") await ladeLehrplan();  // the Lernweg on the side shows the chosen child
}

document.querySelectorAll("[data-reiter]").forEach((knopf) => {
  knopf.addEventListener("click", () => zeigeReiter(knopf.dataset.reiter));
});
Object.keys(zuletzt).forEach((a) => $(`${a}-knopf`).addEventListener("click", () => zeigeReiter(zuletzt[a])));

// Narrow screens: the tabs fold into a menu behind the ☰ button, which names the open tab.
function menueZu(ausser = null) {
  document.querySelectorAll(".reiter").forEach((leiste) => {
    if (leiste === ausser) return;
    leiste.classList.remove("offen");
    leiste.querySelector(".menue-knopf").setAttribute("aria-expanded", "false");
  });
}
document.querySelectorAll(".menue-knopf").forEach((knopf) => knopf.addEventListener("click", () => {
  const offen = knopf.closest(".reiter").classList.toggle("offen");
  knopf.setAttribute("aria-expanded", String(offen));
}));
document.addEventListener("keydown", (ev) => { if (ev.key === "Escape") menueZu(); });
document.addEventListener("click", (ev) => menueZu(ev.target.closest(".reiter")));

// Without a working model the figure cannot answer: say so on every tab of Familie and Einstellungen.
function zeigeModellHinweis() {
  $("modell-fehlt").hidden = modellBereit || !ALLE_KINDER.includes(aktiverReiter) || aktiverReiter === "sprachmodell";
}
$("modell-fehlt-knopf").addEventListener("click", () => zeigeReiter("sprachmodell"));

// ---------- Kinder ----------

const kindName = () => (kinder.find((k) => k.id === aktivesKind) || {}).name || "";

function waehleKind(id) {
  aktivesKind = id;
  sessionStorage.setItem(KIND_KEY, id);
  rmGewaehlt = null;
  const name = kindName();
  $("heute-titel").textContent = kinder.length > 1 ? `Heute: ${name}` : "Heute";
  $("ls-titel").textContent = kinder.length > 1 ? `Lernstand: ${name}` : "Lernstand";
  $("lp-titel").textContent = kinder.length > 1 ? `Lehrplan: ${name}` : "Lehrplan";
  $("fig-titel").textContent = kinder.length > 1 ? `Figur von ${name}` : "Standardfigur";
  // download links of this child
  document.querySelectorAll("a.kind-link").forEach((a) => { a.href = mitKind(a.dataset.href); });
}

function zeigeKinder(d) {
  kinder = d.kinder;
  if (!kinder.some((k) => k.id === aktivesKind)) aktivesKind = kinder.length ? kinder[0].id : null;
  const sel = $("kind-wahl");
  sel.replaceChildren(...kinder.map((k) => new Option(k.name, k.id)));
  sel.value = aktivesKind;
  $("kind-leiste").hidden = kinder.length < 2;
  $("kinder-max").textContent = String(d.max);
  $("reihenfolge-hinweis").hidden = kinder.length < 2;
  $("kind-neu-form").hidden = kinder.length >= d.max;
  zeigeSicherungKind($("sk-kind").value);
  const ul = $("kinder-liste");
  ul.replaceChildren(...kinder.map((k) => {
    const li = document.createElement("li");
    const feld = document.createElement("input");
    feld.type = "text"; feld.maxLength = 20; feld.value = k.name;
    feld.setAttribute("aria-label", `Name von ${k.name}`);
    const umbenennen = document.createElement("button");
    umbenennen.type = "button"; umbenennen.className = "leise"; umbenennen.textContent = "Umbenennen";
    umbenennen.addEventListener("click", () => kindUmbenennen(k, feld.value.trim()));
    li.dataset.id = k.id;
    if (kinder.length > 1) li.append(...reihenfolgeKnoepfe(k, li));
    li.append(feld, umbenennen);
    if (k.pin) {
      const pin = document.createElement("button");
      pin.type = "button"; pin.className = "leise"; pin.textContent = "PIN zurücksetzen";
      pin.setAttribute("aria-label", `PIN von ${k.name} zurücksetzen`);
      pin.addEventListener("click", () => kinderPinZuruecksetzen(k));
      li.append(pin);
    }
    if (kinder.length > 1) {
      const weg = document.createElement("button");
      weg.type = "button"; weg.className = "gefahr"; weg.textContent = "Löschen";
      weg.addEventListener("click", () => kindLoeschen(k));
      li.append(weg);
    }
    return li;
  }));
  waehleKind(aktivesKind);
}

// ---------- Order of the children ----------

const reihenfolge = () => [...$("kinder-liste").children].map((li) => li.dataset.id);

async function speichereReihenfolge(ids) {
  $("kinder-fehler").textContent = "";
  const r = await api("POST", "api/eltern/kinder/reihenfolge", { kinder: ids });
  if (!r.ok) {
    await ladeKinder();  // back to the saved order
    $("kinder-fehler").textContent = fehlerText(r);
    return;
  }
  zeigeKinder(r.data);
  melde("Reihenfolge gespeichert.");
}

function reihenfolgeKnoepfe(k, li) {
  const griff = document.createElement("span");
  griff.className = "griff"; griff.textContent = "⠿"; griff.title = "Ziehen zum Sortieren";
  griff.setAttribute("aria-hidden", "true");  // the arrow buttons do the same
  griff.addEventListener("pointerdown", (ev) => zieheKind(ev, li));
  const platz = kinder.indexOf(k);
  const pfeil = (richtung, zeichen, text) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "leise pfeil"; b.textContent = zeichen;
    b.setAttribute("aria-label", `${k.name} ${text}`);
    b.disabled = !kinder[platz + richtung];
    b.addEventListener("click", async () => {
      const ids = reihenfolge();
      [ids[platz], ids[platz + richtung]] = [ids[platz + richtung], ids[platz]];
      await speichereReihenfolge(ids);
      // the list was drawn again: keep the keyboard on this child
      const knoepfe = [...document.querySelectorAll(`#kinder-liste li[data-id="${k.id}"] .pfeil`)];
      const gleicher = knoepfe[richtung < 0 ? 0 : 1];
      (gleicher && !gleicher.disabled ? gleicher : knoepfe.find((x) => !x.disabled))?.focus();
    });
    return b;
  };
  return [griff, pfeil(-1, "↑", "nach oben"), pfeil(1, "↓", "nach unten")];
}

// Mouse and finger alike (pointer events). The neighbours move around the dragged row, so it never leaves
// the page while it is held.
function zieheKind(ev, li) {
  if (ev.button !== 0 || document.querySelector("#kinder-liste .zieht")) return;
  ev.preventDefault();
  const vorher = reihenfolge();
  li.classList.add("zieht");
  const bewegen = (e) => {
    if (e.pointerId !== ev.pointerId) return;
    for (let n = li.previousElementSibling; n; n = li.previousElementSibling) {
      const r = n.getBoundingClientRect();
      if (e.clientY >= r.top + r.height / 2) break;
      li.after(n);
    }
    for (let n = li.nextElementSibling; n; n = li.nextElementSibling) {
      const r = n.getBoundingClientRect();
      if (e.clientY <= r.top + r.height / 2) break;
      li.before(n);
    }
  };
  const fertig = (e) => {
    if (e.pointerId !== ev.pointerId) return;
    document.removeEventListener("pointermove", bewegen);
    document.removeEventListener("pointerup", fertig);
    document.removeEventListener("pointercancel", fertig);
    li.classList.remove("zieht");
    const ids = reihenfolge();
    if (e.type === "pointercancel") ladeKinder();
    else if (ids.join() !== vorher.join()) speichereReihenfolge(ids);
  };
  document.addEventListener("pointermove", bewegen);
  document.addEventListener("pointerup", fertig);
  document.addEventListener("pointercancel", fertig);
}

async function kinderPinZuruecksetzen(k) {
  $("kinder-fehler").textContent = "";
  if (!window.confirm(`PIN von ${k.name} zurücksetzen? Der Bereich ist danach ohne PIN offen, bis ${k.name} eine neue anlegt.`)) return;
  const r = await api("POST", `api/eltern/kinder/${k.id}/pin-zuruecksetzen`, {});
  if (!r.ok) { $("kinder-fehler").textContent = fehlerText(r); return; }
  zeigeKinder(r.data);
  melde(`PIN von ${k.name} zurückgesetzt.`);
}

async function ladeKinder() {
  const r = await api("GET", "api/eltern/kinder");
  if (r.ok) zeigeKinder(r.data);
}

$("kind-wahl").addEventListener("change", async () => {
  waehleKind($("kind-wahl").value);
  await zeigeReiter(aktiverReiter);
});

$("kind-neu-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  $("kinder-fehler").textContent = "";
  const name = $("kind-neu").value.trim();
  if (!name) { $("kinder-fehler").textContent = "Bitte einen Namen eingeben."; return; }
  const r = await api("POST", "api/eltern/kinder", { name });
  if (!r.ok) { $("kinder-fehler").textContent = fehlerText(r); return; }
  $("kind-neu").value = "";
  zeigeKinder(r.data);
  waehleKind(r.data.neu);
  $("kind-wahl").value = r.data.neu;
  melde(`${name} ist angelegt. Lege jetzt Lernweg und Zeitlimit für ${name} fest.`);
  await zeigeReiter(aktiverReiter);
});

async function kindUmbenennen(k, name) {
  $("kinder-fehler").textContent = "";
  if (name === k.name) return;
  const r = await api("POST", `api/eltern/kinder/${k.id}/name`, { name });
  if (!r.ok) { $("kinder-fehler").textContent = fehlerText(r); return; }
  zeigeKinder(r.data);
  melde("Name geändert.");
}

async function kindLoeschen(k) {
  $("kinder-fehler").textContent = "";
  if (!window.confirm(`${k.name} wirklich löschen? Lernstand, Lernweg, Wörter, Schulstoff und Nutzungszahlen von `
    + `${k.name} werden endgültig gelöscht. Das lässt sich nur mit einer Sicherung rückgängig machen.`)) return;
  const r = await api("POST", `api/eltern/kinder/${k.id}/loeschen`, {});
  if (!r.ok) { $("kinder-fehler").textContent = fehlerText(r); return; }
  zeigeKinder(r.data);
  melde(`${k.name} ist gelöscht.`);
  await zeigeReiter(aktiverReiter);
}

// ---------- Übersicht, Einstellungen, Lernstand ----------

function zelle(tr, text) {
  const td = document.createElement("td");
  td.textContent = text;
  tr.appendChild(td);
}

function uebung(u, art) {
  const x = (u && u[art]) || {};
  return `${x.richtig || 0} / ${x.teilweise || 0} / ${x.falsch || 0}`;
}

// "v0.2.0 · Commit 1411c4b (main, 06.12.2026)", the commit linked to the repository.
// Between two releases: "v0.2.0+3 · Commit ..." (3 commits after v0.2.0).
function zeigeVersion(v) {
  const p = $("version-text");
  if (!v) { p.textContent = "Unbekannt (ohne Git-Verzeichnis gebaut)."; return; }
  const teile = [v.zweig, v.datum ? new Date(v.datum + "T12:00:00").toLocaleDateString("de-DE") : null].filter(Boolean);
  const tag = v.tag || (v.seit_tag ? `${v.seit_tag}+${v.abstand}` : null);
  const vorne = (tag ? `${tag} · ` : "") + "Commit ";
  const hinten = teile.length ? ` (${teile.join(", ")})` : "";
  const nr = document.createElement(v.url ? "a" : "code");
  nr.textContent = v.kurz;
  if (v.url) { nr.href = v.url; nr.rel = "noopener"; }
  p.replaceChildren(document.createTextNode(vorne), nr, document.createTextNode(hinten));
}

async function holeUebersicht() {
  const r = await api("GET", "api/eltern/uebersicht");
  return r.ok ? r.data : null;
}

// Heute: today's minutes, the exception, the demo and the settings of the child's page.
async function ladeHeute() {
  const d = await holeUebersicht();
  if (!d) return;
  const limit = d.limit_heute === null ? "kein Limit (Ausnahme)" : `${d.limit_heute} Minuten`;
  $("heute-text").textContent = `Heute genutzt: ${d.minuten_heute} Minuten. Tageslimit: ${limit}.`;
  $("ausnahme").checked = d.ausnahme_heute;
  const e = d.einstellungen;
  $("limit").value = e.tageslimit_min;
  $("untertitel").checked = !!e.untertitel_standard;
  $("wort-einzeln").checked = e.wort_einzeln !== false;
  $("wortliste").checked = e.wortliste !== false;
  $("abfrage-anzahl").value = e.abfrage_anzahl || 20;
  $("wortzahl").checked = !!e.wortzahl;
  for (const x of $("uebe-stufen").querySelectorAll("input")) x.checked = (e.uebe_stufen || []).includes(x.value);
}

// Lernstand: what the figure noted (help, sessions), the daily numbers and the raw file.
async function ladeLernstand() {
  const d = await holeUebersicht();
  if (!d) return;
  $("lernstand-json").textContent = d.lernstand ? JSON.stringify(d.lernstand, null, 2) : "Noch kein Lernstand gespeichert.";
  const tbody = $("tage");
  tbody.replaceChildren();
  const tage = Object.keys(d.nutzung).sort().reverse();
  let zeilen = 0;
  for (const tag of tage) {
    const z = d.zaehler[tag] || {};
    const u = d.uebungen[tag];
    if (!d.nutzung[tag] && !z.hausaufgabe && !z.manipulation && !u) continue;
    const tr = document.createElement("tr");
    zelle(tr, new Date(tag + "T12:00:00").toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit" }));
    zelle(tr, String(d.nutzung[tag] || 0));
    zelle(tr, String(z.hausaufgabe || 0));
    zelle(tr, String(z.manipulation || 0));
    zelle(tr, uebung(u, "vokabel"));
    zelle(tr, uebung(u, "grammatik"));
    const sp = (d.sprechen || {})[tag];
    zelle(tr, sp ? `${sp.gesprochen} / ${sp.geschrieben}` : "–");
    const nb = (d.nachbereitung || {})[tag] || {};
    zelle(tr, String(nb.mitschrift || 0));
    zelle(tr, String(nb.saetze || 0));
    tbody.appendChild(tr);
    zeilen += 1;
  }
  $("keine-tage").hidden = zeilen > 0;
  // Answers the app replaced before the child saw them (ausgabe.py): only the number.
  const ersetzt = Object.values(d.zaehler).reduce((n, z) => n + (z.ersetzt || 0), 0);
  $("ersetzt").hidden = !ersetzt;
  $("ersetzt").textContent = ersetzt ? `${ersetzt === 1 ? "Eine Antwort" : `${ersetzt} Antworten`} der Figur hat die App `
    + "durch einen festen Text ersetzt, bevor dein Kind sie sehen konnte, weil ein unpassendes Wort oder ein "
    + "unpassender Satz darin stand. Das kann auch ein Fehlalarm sein. Der Inhalt wird nicht gespeichert." : "";

  const b = await api("GET", "api/eltern/bericht");
  if (!b.ok) return;
  zeigeStufeUndUebungen(b.data);
  punkte($("b-hilfe"), b.data.hilfe.map((h) => (h.mal > 1 ? `${h.bereich} (${h.mal}×)` : h.bereich)
    + (h.erklaerung ? ` – ${h.erklaerung}` : "")));
  const fe = b.data.fehler_erklaert || {};
  $("b-fehler").textContent = b.data.wiederkehrende_fehler.length
    ? b.data.wiederkehrende_fehler.map((f) => (fe[f] ? `${f} (${fe[f]})` : f)).join(", ") : "–";
  const ts = $("b-sitzungen");
  ts.replaceChildren();
  b.data.sitzungen.forEach((x) => zeile(ts, [datumKurz(x.datum), String(x.dauer_min ?? "–"), (x.themen || []).join(", "),
    x.verstaendnis || "–", x.antwortlaenge || "–", x.deutschanteil || "–", x.selbstkorrektur || "–"]));
}

// ---------- Grafiken (small SVGs, no library: the page stays offline and keeps its strict CSP) ----------

const SVG = "http://www.w3.org/2000/svg";

function svgEl(name, attrs, text) {
  const el = document.createElementNS(SVG, name);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
  if (text !== undefined) el.textContent = text;
  return el;
}

const tagKurz = (iso) => new Date(iso + "T12:00:00").toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit" });

// Bars per day; the daily limit as a dashed line.
// The drawing is as wide as the card (viewBox = pixels), so the labels keep their size on a phone.
function zeichneBalken(svg, tage, limit) {
  const b = Math.round(Math.min(700, Math.max(280, svg.clientWidth || 600)));
  const [h, l, u] = [b < 450 ? 150 : 160, 28, 20];
  svg.setAttribute("viewBox", `0 0 ${b} ${h}`);
  const werte = tage.map(([, m]) => m);
  const max = Math.max(limit || 0, ...werte, 10);
  const y = (v) => h - u - (v / max) * (h - u - 8);
  const breite = (b - l) / tage.length;
  const teile = [svgEl("line", { x1: l, x2: b, y1: h - u, y2: h - u, class: "achse" })];
  for (const v of [0, Math.round(max / 2), Math.round(max)]) {
    teile.push(svgEl("text", { x: l - 4, y: y(v) + 4, class: "skala", "text-anchor": "end" }, String(v)));
  }
  tage.forEach(([tag, m], i) => {
    if (m > 0) {
      const r = svgEl("rect", { x: l + i * breite + 2, y: y(m), width: breite - 4, height: h - u - y(m), rx: 2, class: "balken" });
      r.appendChild(svgEl("title", {}, `${tagKurz(tag)}: ${m} Minuten`));
      teile.push(r);
    }
    const abstand = b < 450 ? 10 : 7;  // fewer dates on a phone
    if ((tage.length - 1 - i) % abstand === 0 && i >= 3) {
      const letzte = i === tage.length - 1;
      teile.push(svgEl("text", { x: letzte ? b : l + i * breite + breite / 2, y: h - 4, class: "skala",
        "text-anchor": letzte ? "end" : "middle" }, tagKurz(tag)));
    }
  });
  if (limit) teile.push(svgEl("line", { x1: l, x2: b, y1: y(limit), y2: y(limit), class: "grenze" }));
  svg.replaceChildren(...teile);
}

// Lines of percentages per week (0 to 100 %); a week without a value leaves a gap.
function zeichneLinien(svg, wochen, reihen) {
  const [b, h, l, u] = [300, 170, 34, 22];
  const x = (i) => l + 8 + i * ((b - l - 16) / Math.max(1, wochen.length - 1));
  const y = (v) => h - u - (v / 100) * (h - u - 8);
  const teile = [];
  for (const v of [0, 50, 100]) {
    teile.push(svgEl("line", { x1: l, x2: b, y1: y(v), y2: y(v), class: v ? "hilfslinie" : "achse" }));
    teile.push(svgEl("text", { x: l - 4, y: y(v) + 4, class: "skala", "text-anchor": "end" }, `${v} %`));
  }
  wochen.forEach((w, i) => {
    const letzte = i === wochen.length - 1;
    if (i % 2 === (wochen.length - 1) % 2) {
      teile.push(svgEl("text", { x: letzte ? b : x(i), y: h - 4, class: "skala", "text-anchor": letzte ? "end" : "middle" }, tagKurz(w.bis)));
    }
  });
  for (const r of reihen) {
    let pfad = "";
    let neu = true;
    wochen.forEach((w, i) => {
      const v = w[r.feld];
      if (v === null || v === undefined) { neu = true; return; }
      pfad += `${neu ? "M" : "L"}${x(i).toFixed(1)},${y(v).toFixed(1)} `;
      neu = false;
      const p = svgEl("circle", { cx: x(i), cy: y(v), r: 3.5, class: `punkt ${r.klasse}` });
      p.appendChild(svgEl("title", {}, `${r.name}, Woche bis ${tagKurz(w.bis)}: ${v} %`));
      teile.push(p);
    });
    if (pfad) teile.unshift(svgEl("path", { d: pfad.trim(), class: `linie ${r.klasse}` }));
  }
  if (reihen.length > 1) {
    reihen.forEach((r, i) => {
      teile.push(svgEl("rect", { x: l + 8 + i * 110, y: 0, width: 10, height: 10, rx: 2, class: `marke ${r.klasse}` }));
      teile.push(svgEl("text", { x: l + 22 + i * 110, y: 9, class: "skala" }, r.name));
    });
  }
  svg.replaceChildren(...teile);
}

function prozentText(wochen, feld) {
  const mit = wochen.filter((w) => w[feld] !== null && w[feld] !== undefined);
  return mit.length ? `${mit[mit.length - 1][feld]} %` : "–";
}

async function ladeUebersicht() {
  const r = await api("GET", "api/eltern/verlauf");
  if (!r.ok) return;
  const d = r.data;
  const e = d.einschaetzung;
  $("v-einschaetzung").dataset.ton = e.ton;
  $("v-ton").textContent = e.titel;
  punkte($("v-saetze"), e.saetze);
  $("v-empfehlung").hidden = !e.empfehlung;
  $("v-empfehlung").textContent = e.empfehlung ? `Was du tun kannst: ${e.empfehlung}` : "";

  const st = d.sprachstand;
  $("v-stufe").textContent = st.vorlaeufig ? st.gespraech_ger : `${st.gespraech_ger} · ${st.grammatik_ger}`;
  $("v-stufe-seit").textContent = st.vorlaeufig ? "vorläufig, Einschätzung nach der nächsten Sitzung"
    : "Gespräch · Grammatik";
  const tage = Object.entries(d.nutzung).sort();
  const [vorher, jetzt] = d.wochen.slice(-2);
  $("v-minuten").textContent = String(jetzt.minuten);
  const diff = jetzt.minuten - vorher.minuten;
  $("v-minuten-vorher").textContent = `Vorwoche: ${vorher.minuten} (${diff >= 0 ? "+" : ""}${diff})`;
  const w = d.wiederholung;
  $("v-gefestigt").textContent = String(w.gefestigt);
  $("v-gefestigt-von").textContent = !w.gesamt ? "noch keine Einträge"
    : w.gefestigt ? `von ${w.gesamt} Wörtern und Grammatikthemen`
      : `von ${w.gesamt}; ein Eintrag sitzt nach richtigen Antworten an 3 Tagen`;
  const heute = tage.length ? tage[tage.length - 1][1] : 0;
  $("v-heute").textContent = d.limit ? `${heute} / ${d.limit}` : String(heute);
  $("v-heute-text").textContent = d.limit ? "Minuten geübt / Tageslimit" : "Minuten geübt, heute ohne Limit";
  const lw = d.lernweg;
  $("v-lernweg").textContent = lw.aktiv ? `Klasse ${lw.klasse}` : "aus";
  $("v-lernweg-text").textContent = lw.aktiv ? `Station ${lw.station} von ${lw.stationen}` : "freies Gespräch ohne Lehrplan";

  zeichneBalken($("g-zeit"), tage, d.limit);
  const geuebt = tage.filter(([, m]) => m > 0).length;
  $("g-zeit-text").textContent = `An ${geuebt} von 30 Tagen geübt, zusammen ${tage.reduce((s, [, m]) => s + m, 0)} Minuten.`
    + (d.limit ? ` Gestrichelt: Tageslimit (${d.limit} Minuten).` : "");
  zeichneLinien($("g-quote"), d.wochen, [
    { feld: "vokabel", name: "Vokabeln", klasse: "reihe-1" }, { feld: "grammatik", name: "Grammatik", klasse: "reihe-2" }]);
  $("g-quote-text").textContent = `Zuletzt: Vokabeln ${prozentText(d.wochen, "vokabel")}, Grammatik ${prozentText(d.wochen, "grammatik")}. `
    + "Teilweise richtig zählt halb.";
  zeichneLinien($("g-mut"), d.wochen, [{ feld: "gesprochen", name: "Gesprochen", klasse: "reihe-3" }]);
  $("g-mut-text").textContent = `Anteil der Antworten über das Mikrofon, zuletzt ${prozentText(d.wochen, "gesprochen")}. `
    + "Steigt er, traut sich dein Kind mehr.";

  // words per level: known, in practice, not asked yet
  $("ws-rahmen").hidden = !d.wortschatz.length;
  $("ws-leer").hidden = d.wortschatz.length > 0;
  $("ws-zeilen").replaceChildren(...d.wortschatz.map((s) => {
    const tr = document.createElement("tr");
    for (const t of [s.stufe, s.sitzt, s.uebt, s.gesamt - s.sitzt - s.uebt, s.gesamt]) {
      const td = document.createElement("td"); td.textContent = String(t); tr.appendChild(td);
    }
    const balken = document.createElement("div");
    balken.className = "ws-balken"; balken.setAttribute("aria-hidden", "true");
    for (const [n, klasse] of [[s.sitzt, "gekonnt"], [s.uebt, "uebt"]]) {
      const teil = document.createElement("span");
      teil.className = klasse; teil.style.width = `${100 * n / s.gesamt}%`;
      balken.appendChild(teil);
    }
    tr.firstChild.appendChild(balken);
    return tr;
  }));

  // revision boxes: well known, in revision, new; a stacked bar
  const boxen = w.boxen || {};
  const neu = boxen["1"] || 0;
  const teile = [["gefestigt", w.gefestigt, "Gefestigt"], ["wiederholung", w.gesamt - w.gefestigt - neu, "In Wiederholung"], ["neu", neu, "Neu"]];
  $("g-boxen").replaceChildren(...teile.filter(([, n]) => n > 0).map(([k, n, name]) => {
    const div = document.createElement("div");
    div.className = `stapel-teil stapel-${k}`;
    div.style.flexGrow = String(n);
    div.title = `${name}: ${n}`;
    div.textContent = n >= Math.max(3, w.gesamt / 12) ? String(n) : "";
    return div;
  }));
  $("g-boxen").hidden = !w.gesamt;
  $("wdh-text").textContent = w.gesamt
    ? `${w.gefestigt} gefestigt, ${teile[1][1]} in Wiederholung, ${neu} neu. Heute fällig: ${w.faellig}.`
    : "Noch nichts zum Wiederholen. Die Einträge entstehen mit den ersten Übungen.";
  $("wdh-schwach").hidden = !(w.schwach && w.schwach.length);
  $("wdh-schwach").textContent = (w.schwach || []).length
    ? "Braucht noch Übung: " + w.schwach.map((x) => `${x.inhalt} (${x.art === "vokabel" ? "Wort" : "Grammatik"})`).join(", ")
    : "";
}

// Speech recognition: the page lists base and small on the processor. Where the stt service also offers the
// graphics unit (Jetson), the list is rebuilt from what the service reports.
const STT_NAMEN = { base: "schnell (base)", small: "genau (small)", "large-v3-turbo": "sehr genau (large-v3-turbo)" };

async function zeigeSpracherkennung(gewaehlt) {
  const feld = $("stt-modell");
  const r = await api("GET", "api/eltern/spracherkennung");
  const auswahl = (r.ok && r.data.auswahl) || [];
  if (auswahl.some((w) => w.endsWith("@cuda"))) {
    feld.replaceChildren(...auswahl.map((w) => {
      const [name, geraet] = w.split("@");
      return new Option(`${STT_NAMEN[name] || name} · ${geraet === "cuda" ? "Grafikeinheit" : "Prozessor"}`, w);
    }));
  }
  if (![...feld.options].some((o) => o.value === gewaehlt)) {
    feld.add(new Option(`${gewaehlt}: auf diesem Gerät nicht verfügbar, es gilt der Standard`, gewaehlt));
  }
  feld.value = gewaehlt;
}

async function ladeEinstellungen() {
  await ladeKinder();
  const d = await holeUebersicht();
  if (!d) return;
  zeigeVersion(d.version);
  const e = d.einstellungen;
  await zeigeSpracherkennung(e.stt_modell || "small");
  $("modell-standard").textContent = `Standard aus .env (${e.modell_standard || "–"})`;
  $("modell").value = e.modell || "";
  const namen = { claude: "Claude", openai: "OpenAI", ollama: "Ollama" };
  $("anbieter-standard").textContent = `Standard aus .env (${namen[e.anbieter_standard] || "Claude"})`;
  $("anbieter-standard").dataset.standard = e.anbieter_standard || "claude";
  // Only providers that are switched on can be chosen; with Claude alone there is nothing to choose.
  const frei = e.anbieter_frei || ["claude"];
  [...$("anbieter").options].forEach((o) => { o.hidden = o.disabled = Boolean(o.value) && !frei.includes(o.value); });
  $("anbieter-zeile").hidden = frei.length < 2;
  $("anbieter").value = frei.includes(e.anbieter) ? e.anbieter : "";
  modellWahl.openai = { gespeichert: e.openai_modell || "", standard: e.openai_modell_standard || "–", liste: null };
  modellWahl.ollama = { gespeichert: e.ollama_modell || "", standard: e.ollama_modell_standard || "–", liste: null };
  $("ollama-url").value = e.ollama_url || "";
  $("ollama-url").placeholder = `Standard aus .env: ${e.ollama_url_standard || "–"}`;
  // fresh lists: the saved choice applies again, not one left over in the select
  $("openai-modell").replaceChildren();
  $("ollama-modell").replaceChildren();
  zeigeAnbieter();
  const ul = $("adressen");
  ul.replaceChildren();
  (d.adressen || []).forEach((url) => {
    const li = document.createElement("li");
    const a = document.createElement("a");
    a.href = url; a.textContent = url;
    li.appendChild(a); ul.appendChild(li);
  });
  await ladeSchluessel();
  $("orte").value = (e.ortsliste || []).join("\n");
  $("sperre").value = (e.sperrliste || []).join("\n");
}

$("ausnahme").addEventListener("change", async () => {
  const r = await api("POST", "api/eltern/ausnahme", { heute: $("ausnahme").checked });
  if (r.ok) { melde($("ausnahme").checked ? "Heute gilt kein Zeitlimit." : "Das Tageslimit gilt wieder."); await ladeHeute(); }
  else melde(fehlerText(r), true);
});

$("demo").addEventListener("click", async () => {
  const r = await api("POST", "api/eltern/demo", {});
  if (r.ok) window.location.href = "./";
  else melde(fehlerText(r), true);
});

const zeilenListe = (text) => text.split("\n").map((s) => s.trim()).filter(Boolean);

// Each card sends only its own fields: child fields go to the chosen child, the others to the family.
async function speichereEinstellungen(werte, fehler422, nachher) {
  const r = await api("POST", "api/eltern/einstellungen", werte);
  if (r.ok) { melde("Gespeichert."); await nachher(); }
  else melde(r.status === 422 ? fehler422 : fehlerText(r), true);
}

$("kind-einstellungen-speichern").addEventListener("click", () => speichereEinstellungen({
  tageslimit_min: Number($("limit").value),
  untertitel_standard: $("untertitel").checked,
  wort_einzeln: $("wort-einzeln").checked,
  wortliste: $("wortliste").checked,
  abfrage_anzahl: Number($("abfrage-anzahl").value),
  wortzahl: $("wortzahl").checked,
  uebe_stufen: [...$("uebe-stufen").querySelectorAll("input:checked")].map((x) => x.value),
}, "Tageslimit 1 bis 30 Minuten, Abfrage 5 bis 50 Wörter.", ladeHeute));

$("schutz-speichern").addEventListener("click", () => speichereEinstellungen({
  ortsliste: zeilenListe($("orte").value),
  sperrliste: zeilenListe($("sperre").value),
}, "Höchstens 30 Orte und 50 Namen.", ladeEinstellungen));

// Model lists of OpenAI and Ollama come from the provider itself (Ollama: the models pulled there).
const modellWahl = { openai: null, ollama: null };
const modellAnfrage = { openai: 0, ollama: 0 };  // only the latest request may fill the list

function fuelleModelle(anbieter) {
  const w = modellWahl[anbieter];
  const sel = $(`${anbieter}-modell`);
  const aktuell = sel.options.length ? sel.value : w.gespeichert;
  const namen = [...(w.liste || [])];
  if (w.gespeichert && !namen.includes(w.gespeichert)) namen.unshift(w.gespeichert);
  sel.replaceChildren(new Option(`Standard aus .env (${w.standard})`, ""));
  namen.forEach((n) => sel.add(new Option(w.liste && !w.liste.includes(n) ? `${n} (dort nicht gefunden)` : n, n)));
  sel.value = namen.includes(aktuell) ? aktuell : "";
}

async function ladeModelle(anbieter) {
  const info = $(`${anbieter}-liste-info`);
  info.textContent = "Frage die verfügbaren Modelle ab …";
  info.classList.remove("warnung");
  const nr = ++modellAnfrage[anbieter];
  const url = anbieter === "ollama" ? $("ollama-url").value.trim() : "";
  const r = await api("GET", `api/eltern/sprachmodelle?anbieter=${anbieter}` + (url ? `&url=${encodeURIComponent(url)}` : ""));
  if (nr !== modellAnfrage[anbieter]) return;
  const fehler = r.ok ? null
    : (r.status === 422 && !(r.data && r.data.fehler) ? "Die Adresse sieht nicht richtig aus, z. B. http://rechner:11434" : fehlerText(r));
  modellWahl[anbieter].liste = r.ok ? r.data.modelle : null;
  fuelleModelle(anbieter);
  const hinweis = fehler || (r.ok && r.data.hinweis);
  info.textContent = hinweis || `${r.data.modelle.length} Modelle gefunden.`;
  info.classList.toggle("warnung", Boolean(hinweis));
}

$("ollama-pruefen").addEventListener("click", () => ladeModelle("ollama"));

// The provider's own fields only; the note for providers other than Claude says what leaves the house.
// The provider in the select (unsaved choice included), "" meaning the one from .env.
const gewaehlterAnbieter = () => $("anbieter").value || $("anbieter-standard").dataset.standard || "claude";

function zeigeAnbieter() {
  const a = gewaehlterAnbieter();
  $("claude-wahl").hidden = a !== "claude";
  $("openai-wahl").hidden = a !== "openai";
  $("ollama-wahl").hidden = a !== "ollama";
  $("claude-schluessel").hidden = a !== "claude";
  $("openai-schluessel").hidden = a !== "openai";
  $("schluessel-karte").hidden = a === "ollama";
  $("fremd-hinweis").hidden = a === "claude";
  if (a !== "claude" && modellWahl[a]) {
    fuelleModelle(a);
    if (modellWahl[a].liste === null) ladeModelle(a);
  }
  $("fremd-daten").textContent = a === "openai"
    ? "Der Gesprächstext geht dann für jede Antwort an OpenAI statt an Anthropic. Dazu brauchst du unten einen OpenAI-Schlüssel."
    : "Der Gesprächstext bleibt dann im Heimnetz: Er geht nur an den Rechner, auf dem Ollama läuft.";
}
$("anbieter").addEventListener("change", () => zeigeAnbieter());

$("stt-speichern").addEventListener("click", () => speichereEinstellungen({
  stt_modell: $("stt-modell").value,
}, "Bitte die Auswahl prüfen.", ladeEinstellungen));

$("einstellungen-speichern").addEventListener("click", () => speichereEinstellungen({
  modell: $("modell").value || null,
  anbieter: $("anbieter").value || null,
  openai_modell: $("openai-modell").value || null,
  ollama_modell: $("ollama-modell").value || null,
  ollama_url: $("ollama-url").value.trim() || null,
}, "Bitte die Auswahl prüfen. Die Ollama-Adresse sieht so aus: http://rechner:11434", ladeEinstellungen));

$("lernstand-loeschen").addEventListener("click", async () => {
  if (!window.confirm("Lernstand wirklich löschen? Das lässt sich nicht rückgängig machen.")) return;
  const r = await api("POST", "api/eltern/lernstand/loeschen", {});
  if (r.ok) { melde("Lernstand gelöscht."); await ladeLernstand(); }
  else melde(fehlerText(r), true);
});

$("ls-datei").addEventListener("change", () => {
  const f = $("ls-datei").files[0];
  $("ls-datei-name").textContent = f ? f.name : "Keine Datei ausgewählt";
  $("ls-import").disabled = !f;
  $("ls-fehler").textContent = "";
});

$("ls-import").addEventListener("click", async () => {
  const datei = $("ls-datei").files[0];
  if (!datei) return;
  if (datei.size > 20 * 1024 * 1024) { $("ls-fehler").textContent = "Die Datei ist zu groß (höchstens 20 MB)."; return; }
  if (!window.confirm("Lernstand einspielen? Der aktuelle Lernstand wird durch die Datei ersetzt.")) return;
  const r = await api("POST", "api/eltern/lernstand/import", datei, { "Content-Type": "application/json" });
  if (r.ok) {
    $("ls-datei").value = "";
    $("ls-datei-name").textContent = "Keine Datei ausgewählt";
    $("ls-import").disabled = true;
    $("ls-fehler").textContent = "";
    melde(`Lernstand eingespielt: ${r.data.sitzungen} Sitzungen. Das Gespräch auf der Kinderseite beginnt neu.`);
    await ladeLernstand();
  } else {
    $("ls-fehler").textContent = fehlerText(r);
  }
});

// ---------- API-Schlüssel ----------

function zeigeSchluessel(d) {
  const quellen = { elternbereich: "im Elternbereich gespeichert", env: "aus der Datei .env" };
  const name = { claude: "Claude", openai: "OpenAI", ollama: "Ollama" }[d.anbieter] || "Claude";
  // Without a key to check, "ready" would only guess: for Ollama the model list below shows the connection.
  $("anbieter-status").textContent = `Aktiv: ${name}.` + (d.bereit ? (d.geprueft ? " Bereit." : " Ob es erreichbar ist, zeigt die Modellliste unten.")
    : d.anbieter === "ollama" ? " Die Verbindung ist nicht bereit."
    : " Ohne passenden Schlüssel kann Emily nicht antworten.");
  $("anbieter-status").classList.toggle("warnung", !d.bereit);
  $("key-status").textContent = d.quelle
    ? `Schlüssel …${d.ende}, ${quellen[d.quelle]}.`
    : "Es ist noch kein Claude-Schlüssel hinterlegt.";
  $("key-status").classList.toggle("warnung", !d.quelle && d.anbieter === "claude");
  $("key-loeschen").hidden = d.quelle !== "elternbereich";
  modellBereit = Boolean(d.bereit);
  $("guthaben-leer").hidden = !d.stoerung;
  $("guthaben-titel").textContent = d.stoerung === "limit" ? "Das Ausgabenlimit in der Claude Console ist erreicht."
    : "Das Claude-Guthaben ist aufgebraucht.";
  zeigeModellHinweis();
  const o = d.openai || {};
  $("okey-status").textContent = o.quelle
    ? `Schlüssel …${o.ende}, ${quellen[o.quelle]}.`
    : "Es ist kein OpenAI-Schlüssel hinterlegt.";
  $("okey-status").classList.toggle("warnung", !o.quelle && d.anbieter === "openai");
  $("okey-loeschen").hidden = o.quelle !== "elternbereich";
}

async function ladeSchluessel() {
  const r = await api("GET", "api/eltern/apikey");
  if (r.ok) zeigeSchluessel(r.data);
}

$("key-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const key = $("key-neu").value.trim();
  $("key-fehler").textContent = "";
  if (!/^sk-ant-[A-Za-z0-9_-]{20,250}$/.test(key)) { $("key-fehler").textContent = "Das sieht nicht wie ein Claude-API-Schlüssel aus."; return; }
  $("key-fehler").textContent = "Prüfe …";
  const r = await api("POST", "api/eltern/apikey", { key });
  $("key-fehler").textContent = "";
  if (r.ok) { $("key-neu").value = ""; zeigeSchluessel(r.data); melde("Schlüssel geprüft und gespeichert."); }
  else $("key-fehler").textContent = fehlerText(r);
});

$("key-loeschen").addEventListener("click", async () => {
  if (!window.confirm("Schlüssel aus dem Elternbereich entfernen? Danach gilt nur noch ein Schlüssel aus .env, falls vorhanden.")) return;
  const r = await api("POST", "api/eltern/apikey/loeschen", {});
  if (r.ok) { zeigeSchluessel(r.data); melde("Schlüssel entfernt."); }
  else melde(fehlerText(r), true);
});

$("okey-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const key = $("okey-neu").value.trim();
  $("okey-fehler").textContent = "";
  if (!/^sk-[A-Za-z0-9_-]{20,250}$/.test(key)) { $("okey-fehler").textContent = "Das sieht nicht wie ein OpenAI-Schlüssel aus."; return; }
  $("okey-fehler").textContent = "Prüfe …";
  const r = await api("POST", "api/eltern/openaikey", { key });
  $("okey-fehler").textContent = "";
  if (r.ok) {
    $("okey-neu").value = ""; zeigeSchluessel(r.data); melde("Schlüssel geprüft und gespeichert.");
    if (modellWahl.openai && gewaehlterAnbieter() === "openai") ladeModelle("openai");
  }
  else $("okey-fehler").textContent = fehlerText(r);
});

$("okey-loeschen").addEventListener("click", async () => {
  if (!window.confirm("OpenAI-Schlüssel aus dem Elternbereich entfernen? Danach gilt nur noch ein Schlüssel aus .env, falls vorhanden.")) return;
  const r = await api("POST", "api/eltern/openaikey/loeschen", {});
  if (r.ok) { zeigeSchluessel(r.data); melde("Schlüssel entfernt."); }
  else melde(fehlerText(r), true);
});

// ---------- Sicherung ----------

$("sicherung-datei").addEventListener("change", () => {
  const f = $("sicherung-datei").files[0];
  $("sicherung-name").textContent = f ? f.name : "Keine Datei ausgewählt";
  $("sicherung-einspielen").disabled = !f;
  $("sicherung-fehler").textContent = "";
});

$("sicherung-einspielen").addEventListener("click", async () => {
  const datei = $("sicherung-datei").files[0];
  if (!datei) return;
  if (datei.size > 20 * 1024 * 1024) { $("sicherung-fehler").textContent = "Die Datei ist zu groß (höchstens 20 MB)."; return; }
  if (!window.confirm("Familiensicherung einspielen? Alle Kinder mit ihren Daten, die Einstellungen und die Figur werden durch die Datei ersetzt.")) return;
  const r = await api("POST", "api/eltern/sicherung", datei, { "Content-Type": "application/json" });
  if (r.ok) {
    $("sicherung-datei").value = "";
    $("sicherung-name").textContent = "Keine Datei ausgewählt";
    $("sicherung-einspielen").disabled = true;
    $("sicherung-fehler").textContent = "";
    melde(`Sicherung eingespielt: ${r.data.name}, ${r.data.kinder.length} ${r.data.kinder.length === 1 ? "Kind" : "Kinder"}, `
      + `${r.data.sitzungen} Sitzungen im Lernstand.`);
    await zeigeBereich();
  } else {
    $("sicherung-fehler").textContent = fehlerText(r);
  }
});

$("sk-datei").addEventListener("change", () => {
  const f = $("sk-datei").files[0];
  $("sk-datei-name").textContent = f ? f.name : "Keine Datei ausgewählt";
  $("sk-ersetzen").disabled = !f;
  $("sk-neu").disabled = !f || kinder.length >= Number($("kinder-max").textContent);
  $("sk-fehler").textContent = "";
});

// The child of the backup card in Familie (independent of the child chosen in the Dashboard).
function zeigeSicherungKind(id) {
  const sel = $("sk-kind");
  sel.replaceChildren(...kinder.map((k) => new Option(k.name, k.id)));
  sel.value = kinder.some((k) => k.id === id) ? id : (aktivesKind || "");
  $("sk-laden").href = `api/eltern/sicherung/kind?kind=${encodeURIComponent(sel.value)}`;
}
$("sk-kind").addEventListener("change", () => zeigeSicherungKind($("sk-kind").value));

async function kindEinspielen(ziel) {
  const datei = $("sk-datei").files[0];
  if (!datei) return;
  if (datei.size > 20 * 1024 * 1024) { $("sk-fehler").textContent = "Die Datei ist zu groß (höchstens 20 MB)."; return; }
  const sel = $("sk-kind");
  const name = sel.selectedOptions[0] ? sel.selectedOptions[0].text : "";
  if (ziel === "ersetzen" && !window.confirm(`Daten von ${name} ersetzen? Figur, Lernstand, Lernweg, Wörter, Schulstoff `
    + "und Nutzungszahlen werden durch die Datei ersetzt. Der Name bleibt.")) return;
  const ziel_kind = ziel === "ersetzen" ? `&kind=${encodeURIComponent(sel.value)}` : "";
  const r = await api("POST", `api/eltern/sicherung/kind?ziel=${ziel}${ziel_kind}`, datei, { "Content-Type": "application/json" });
  if (!r.ok) { $("sk-fehler").textContent = fehlerText(r); return; }
  $("sk-datei").value = "";
  $("sk-datei-name").textContent = "Keine Datei ausgewählt";
  $("sk-ersetzen").disabled = true;
  $("sk-neu").disabled = true;
  $("sk-fehler").textContent = "";
  zeigeKinder({ kinder: r.data.kinder, max: Number($("kinder-max").textContent) });
  zeigeSicherungKind(r.data.kind.id);
  melde(`Eingespielt für ${r.data.kind.name}: ${r.data.sitzungen} Sitzungen im Lernstand.`);
}
$("sk-ersetzen").addEventListener("click", () => kindEinspielen("ersetzen"));
$("sk-neu").addEventListener("click", () => kindEinspielen("neu"));

// ---------- Bericht ----------

const datumKurz = (d) => new Date(d + "T12:00:00").toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit" });
const ERGEBNIS = { richtig: "✓ richtig", teilweise: "~ teilweise", falsch: "✗ falsch" };

function zeile(tbody, werte) {
  const tr = document.createElement("tr");
  werte.forEach((w) => zelle(tr, w));
  tbody.appendChild(tr);
}

function punkte(ul, eintraege) {
  ul.replaceChildren();
  eintraege.forEach((e) => { const li = document.createElement("li"); li.textContent = e; ul.appendChild(li); });
}

// ---------- Wörter (one learning memory) ----------

function wortStand(w, ab) {
  if (w.box === 0) return "noch nicht geübt";
  const stand = w.sitzt ? "sitzt" : w.box <= 1 ? "neu" : `übt noch (${w.box} von ${ab})`;
  const teile = [stand];
  if (w.falsch) teile.push(`${w.falsch}× nicht gewusst`);
  if (w.faellig && !w.sitzt) teile.push("heute dran");
  return teile.join(", ");
}

function zeigeWoerterTabelle(d) {
  const tbody = $("w-tabelle");
  tbody.replaceChildren();
  for (const w of d.woerter) {
    const tr = document.createElement("tr");
    const herkunft = [w.buch ? "Vokabelbuch" : "", w.schulstoff ? "Schulstoff" : ""].filter(Boolean).join(", ") || "Gespräch";
    for (const t of [w.en, w.de || "–", herkunft, wortStand(w, d.sitzt_ab), w.verstanden || "–"]) {
      const td = document.createElement("td"); td.textContent = t; tr.appendChild(td);
    }
    const td = document.createElement("td");
    const knopf = (text, titel, was) => {
      const b = document.createElement("button");
      b.className = "leise"; b.type = "button"; b.textContent = text; b.title = titel;
      b.addEventListener("click", () => wortAktion(was, w.en));
      td.appendChild(b);
    };
    if (w.de && w.sitzt) knopf("wieder üben", "Fängt neu an und kommt ins Vokabelbuch", "aufnehmen");
    else if (w.de && !w.buch) knopf("ins Vokabelbuch", "Kommt öfter dran; der Stand bleibt", "aufnehmen");
    if (w.buch) knopf("aus dem Vokabelbuch", "Der Stand bleibt erhalten", "aus-dem-buch");
    if (w.box > 0) knopf("vergessen", "Löscht den Stand dieses Wortes", "vergessen");
    tr.appendChild(td);
    tbody.appendChild(tr);
  }
  $("w-leer").hidden = d.woerter.length > 0;
}

async function ladeWoerterTabelle() {
  const r = await api("GET", "api/eltern/woerter");
  if (r.ok) zeigeWoerterTabelle(r.data);
}

async function wortAktion(was, en, de) {
  const r = await api("POST", `api/eltern/woerter/${was}`, de === undefined ? { en } : { en, de });
  if (!r.ok) { melde(fehlerText(r), true); return false; }
  zeigeWoerterTabelle(r.data);
  return true;
}

$("vb-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const en = $("vb-en").value.trim(), de = $("vb-de").value.trim();
  if (!en || !de) { melde("Bitte das englische Wort und die deutsche Bedeutung eingeben.", true); return; }
  if (await wortAktion("aufnehmen", en, de)) { $("vb-en").value = ""; $("vb-de").value = ""; melde("Wort ins Vokabelbuch aufgenommen."); }
});

async function ladeWoerter() {
  await ladeWoerterTabelle();
  const r = await api("GET", "api/eltern/bericht");
  if (r.ok) $("b-wiederholen").textContent = r.data.wiederholen.length ? r.data.wiederholen.join(", ") : "–";
}

async function ladeLernweg() {
  await ladeLehrplan();
}

// Level and exercises (from the report): shown in the Lernstand tab.
function zeigeStufeUndUebungen(d) {
  const st = d.sprachstand;
  $("b-stufe").textContent = `${st.gespraech_ger} (${st.gespraech})`;
  $("b-grammatik").textContent = st.vorlaeufig ? "noch nicht eingeschätzt" : `${st.grammatik_ger} (${st.grammatik})`;
  $("b-vorlaeufig").hidden = !st.vorlaeufig;
  $("b-grund-gespraech").textContent = st.text_gespraech;
  $("b-grund-grammatik").textContent = st.text_grammatik;
  // the line of the level list below, in words: what the figure does on this level
  const zeile = [...document.querySelectorAll("#lernstand details.mehr li")].find((li) => li.textContent.startsWith(`${st.gespraech} `));
  $("b-stufe-text").textContent = zeile ? `So spricht die Figur: ${zeile.textContent.replace(/^S\d \([^)]*\):\s*/, "")}` : "";
  punkte($("b-wechsel"), d.stufenwechsel.map((w) => `${datumKurz(w.datum)}: ${w.von} → ${w.nach}${w.begruendung ? " – " + w.begruendung : ""}`));

  for (const art of ["vokabel", "grammatik"]) {
    const b = d.bilanz[art];
    $(`b-quote-${art}`).textContent = b.quote === null ? "–" : `${b.quote} %`;
    $(`b-detail-${art}`).textContent = b.gesamt ? `${b.gesamt} Übungen: ${b.richtig} richtig, ${b.teilweise} teilweise, ${b.falsch} falsch` : "noch keine";
  }
  const tu = $("b-uebungen");
  tu.replaceChildren();
  d.uebungen.forEach((u) => zeile(tu, [datumKurz(u.datum), u.art === "vokabel" ? "Vokabel" : "Grammatik", u.inhalt, ERGEBNIS[u.ergebnis] || u.ergebnis]));
  $("b-keine-uebungen").hidden = d.uebungen.length > 0;
}

// ---------- Schulstoff ----------

// One entry per line; "left = right". Also accepted: tab (copied from a spreadsheet or table), " - ", " – ", ";".
const TRENNER = ["\t", "=", " – ", " — ", " - ", ";"];

function teileZeile(zeile) {
  for (const t of TRENNER) {
    const i = zeile.indexOf(t);
    if (i > 0) return [zeile.slice(0, i).trim(), zeile.slice(i + t.length).trim()];
  }
  return [zeile.trim(), ""];
}

function zeilen(id) {
  // Bullets and numbering from copied lists ("- cat", "1. cat", "• cat") are removed.
  return $(id).value.split(/\r?\n/).map((z) => z.replace(/^\s*(?:[-•*·]|\d+[.)])\s+/, "").trim()).filter(Boolean);
}

const SCHULSTOFF = {
  vokabeln: { max: 2000, links: 80, rechts: 80, name: "Vokabeln" },
  themen: { max: 20, links: 80, rechts: 0, name: "Themen" },
  grammatik: { max: 10, links: 80, rechts: 160, name: "Grammatikthemen" },
};

function zaehleSchulstoff() {
  for (const [id, r] of Object.entries(SCHULSTOFF)) {
    const n = zeilen(id).length;
    $(`${id}-zaehler`).textContent = `${n} / ${r.max}`;
    $(`${id}-zaehler`).classList.toggle("fehler", n > r.max);
  }
}
Object.keys(SCHULSTOFF).forEach((id) => $(id).addEventListener("input", zaehleSchulstoff));

function setzeZeilen(id, eintraege) {
  $(id).value = eintraege.join("\n");
}

// Built-in course: school type -> grade -> building block, the Lernweg (roadmap), the report table,
// worksheets per block, repetition of old blocks, updates of the course file and feedback.
let lehrplan = null;
let rmGewaehlt = null;

const datumLang = (d) => new Date(d + "T12:00:00").toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric" });

function fuelleKlassen(schulform, klasse) {
  const sel = $("lp-klasse");
  sel.replaceChildren();
  const ks = lehrplan.schulformen[schulform].klassen;
  for (const k of ks) sel.append(new Option(`Klasse ${k}`, String(k)));
  sel.value = String(ks.includes(klasse) ? klasse : ks[0]);
}

// Look back at the end of a stage: the numbers are for the parents only, the child sees none.
function rueckblickText(c) {
  const inh = c.inhalte || [];
  const richtig = inh.filter((i) => i.stand === "richtig").length;
  const gefragt = inh.filter((i) => i.stand !== null).length;
  const offen = inh.filter((i) => i.stand !== null && i.stand !== "richtig").map((i) => i.inhalt);
  return c.bestanden ? "Geschafft, nach dieser Sitzung geht die Reise weiter."
    : `${richtig} von ${inh.length} Inhalten richtig, ${inh.length - gefragt} noch nicht gefragt`
      + (offen.length ? `; kommt noch einmal: ${offen.slice(0, 6).join(", ")}.` : ".");
}

function fuelleBausteine(klasse, baustein) {
  const sel = $("lp-baustein");
  const liste = $("lp-liste");
  sel.replaceChildren();
  liste.replaceChildren();
  lehrplan.klassen[klasse].forEach((b, i) => {
    sel.append(new Option(`${i + 1}. ${b.titel}`, String(i)));
    const li = document.createElement("li");
    const t = document.createElement("strong");
    t.textContent = b.titel;
    const g = document.createElement("div");
    g.className = "leise-text";
    g.textContent = `Grammatik: ${b.grammatik.join("; ")} · Wörter: ${b.wortschatz.join(", ")} · etwa ${b.sitzungen} Sitzungen`;
    li.append(t, g);
    liste.append(li);
  });
  sel.value = String(baustein < lehrplan.klassen[klasse].length ? baustein : 0);
  $("lp-liste-titel").textContent = `Alle Stationen von Klasse ${klasse} ansehen`;
}

// State of one block of the current grade: fertig | aktuell | wiederholung | offen, plus its progress entry.
function bausteinZustand(i) {
  const d = lehrplan;
  const b = d.klassen[d.klasse][i];
  const e = ((d.fortschritt || {})[String(d.klasse)] || {})[b.titel] || null;
  let zustand = "offen";
  if (d.wiederholung && d.wiederholung.klasse === d.klasse && d.wiederholung.baustein === i) zustand = "wiederholung";
  else if (i === d.baustein) zustand = "aktuell";
  else if (e && e.abgeschlossen) zustand = "fertig";
  return { b, e, zustand };
}

function uebungenText(e) {
  if (!e) return "–";
  const u = e.uebungen;
  const n = u.richtig + u.teilweise + u.falsch;
  return n ? `${u.richtig} ✓ · ${u.teilweise} ~ · ${u.falsch} ✗` : "–";
}

function zeigeRoadmap() {
  const d = lehrplan;
  const liste = d.klassen[d.klasse];
  const fertig = liste.filter((_, i) => bausteinZustand(i).zustand === "fertig" || ((d.fortschritt[String(d.klasse)] || {})[liste[i].titel] || {}).abgeschlossen).length;
  $("rm-kopf").textContent = d.aktiv ? `${d.schulformen[d.schulform].name} · Klasse ${d.klasse}` : "Lehrplan ist aus";
  $("rm-zahl").textContent = `${fertig} von ${liste.length} Stationen abgeschlossen`;
  $("rm-fuellung").style.width = `${Math.round((fertig / liste.length) * 100)}%`;
  const w = d.wiederholung;
  $("rm-wdh").hidden = !w;
  if (w) $("rm-wdh").textContent = `Wiederholung läuft: „${d.klassen[w.klasse][w.baustein].titel}“${w.klasse !== d.klasse ? ` (Klasse ${w.klasse})` : ""}. Danach geht es mit „${liste[d.baustein].titel}“ weiter.`;
  const ol = $("rm-liste");
  ol.replaceChildren();
  liste.forEach((_, i) => {
    const { b, e, zustand } = bausteinZustand(i);
    const li = document.createElement("li");
    li.className = zustand;
    const knopf = document.createElement("button");
    knopf.type = "button";
    knopf.className = "rm-punkt" + (rmGewaehlt === i ? " gewaehlt" : "");
    const marke = document.createElement("span");
    marke.className = "rm-marke";
    marke.textContent = zustand === "fertig" ? "✓" : zustand === "wiederholung" ? "↻" : String(i + 1);
    const titel = document.createElement("span");
    titel.className = "rm-titel";
    titel.textContent = b.titel;
    const info = document.createElement("span");
    info.className = "rm-info";
    if (zustand === "aktuell" && e && e.festigung) info.textContent = "jetzt dran · Festigung: eine Sitzung mehr, weil es noch nicht sitzt";
    else if (zustand === "aktuell") info.textContent = `jetzt dran · ${Math.min(d.schritt, b.anlaesse.length)} von ${b.anlaesse.length} Anlässen`;
    else if (zustand === "wiederholung") info.textContent = `Wiederholung · ${d.wiederholung.schritt} von ${b.anlaesse.length}`;
    else if (zustand === "fertig") info.textContent = `abgeschlossen ${datumKurz(e.abgeschlossen)}${e.wiederholt ? ` · ${e.wiederholt}× wiederholt` : ""}`;
    else info.textContent = e && e.sitzungen ? `${e.sitzungen} Sitzungen` : `etwa ${b.sitzungen} Sitzungen`;
    knopf.setAttribute("aria-label", `${i + 1}. ${b.titel}: ${info.textContent}`);
    knopf.append(titel, info);
    li.append(marke, knopf);
    knopf.addEventListener("click", () => { rmGewaehlt = rmGewaehlt === i ? null : i; zeigeRoadmap(); });
    ol.append(li);
  });
  zeigeDetail();
}

function zeigeDetail() {
  const box = $("rm-detail");
  if (rmGewaehlt === null || !lehrplan.klassen[lehrplan.klasse][rmGewaehlt]) { box.hidden = true; return; }
  const i = rmGewaehlt;
  const { b, e, zustand } = bausteinZustand(i);
  box.hidden = false;
  box.replaceChildren();
  const h = document.createElement("h3");
  h.textContent = `${i + 1}. ${b.titel}`;
  const dl = document.createElement("dl");
  const STATUS = { fertig: "abgeschlossen", aktuell: "wird gerade geübt", wiederholung: "wird wiederholt", offen: "noch offen" };
  const felder = [
    ["Stand", STATUS[zustand] + (e && e.abgeschlossen ? ` (${datumLang(e.abgeschlossen)})` : "")],
    ["Sitzungen", e ? String(e.sitzungen) : "0"],
    ["Zuletzt", e && e.zuletzt ? datumLang(e.zuletzt) : "–"],
    ["Wiederholt", e && e.wiederholt ? `${e.wiederholt}×` : "–"],
    ["Übungen", uebungenText(e)],
    ["Grammatik", b.grammatik.join("; ")],
    ["Wörter", b.wortschatz.join(", ")],
  ];
  for (const [k, v] of felder) {
    const dt = document.createElement("dt"); dt.textContent = k;
    const dd = document.createElement("dd"); dd.textContent = v;
    dl.append(dt, dd);
  }
  const knoepfe = document.createElement("div");
  knoepfe.className = "zeile";
  const blatt = document.createElement("button");
  blatt.type = "button";
  blatt.textContent = "Übungsblatt (PDF)";
  blatt.addEventListener("click", () => ladeBlatt(i, false, blatt));
  knoepfe.append(blatt);
  if (b.blatt) {
    const neu = document.createElement("button");
    neu.type = "button";
    neu.className = "leise";
    neu.textContent = "Neu erstellen";
    neu.addEventListener("click", () => ladeBlatt(i, true, neu));
    knoepfe.append(neu);
  }
  if (zustand === "wiederholung") {
    const stopp = document.createElement("button");
    stopp.type = "button";
    stopp.className = "leise";
    stopp.textContent = "Wiederholung beenden";
    stopp.addEventListener("click", () => setzeWiederholung(null));
    knoepfe.append(stopp);
  } else if (zustand !== "aktuell" && lehrplan.aktiv) {
    const wdh = document.createElement("button");
    wdh.type = "button";
    wdh.className = "leise";
    wdh.textContent = "Wiederholen";
    wdh.addEventListener("click", () => setzeWiederholung(i));
    knoepfe.append(wdh);
  }
  const hinweis = document.createElement("p");
  hinweis.className = "leise-text";
  hinweis.textContent = b.blatt
    ? "Das Übungsblatt ist gespeichert; Herunterladen kostet nichts. „Neu erstellen“ fragt Claude erneut (einige Cent)."
    : "Beim ersten Herunterladen erstellt Claude das Blatt (einige Cent, bis zu einer Minute); danach ist es gespeichert.";
  box.append(h, dl, knoepfe, hinweis);
}

async function ladeBlatt(i, neu, knopf) {
  const alt = knopf.textContent;
  knopf.disabled = true;
  knopf.textContent = neu || !lehrplan.klassen[lehrplan.klasse][i].blatt ? "Wird erstellt …" : "Wird geladen …";
  try {
    const r = await fetch(mitKind(`api/eltern/lehrplan/blatt?klasse=${lehrplan.klasse}&baustein=${i}${neu ? "&neu=1" : ""}`), { credentials: "same-origin" });
    if (r.status === 401) { zeigeAnmeldung(); return; }
    if (!r.ok || r.headers.get("content-type") !== "application/pdf") {
      let text = "Das Übungsblatt ging gerade nicht.";
      try { text = (await r.json()).fehler || text; } catch (_) { /* no JSON */ }
      melde(text, true);
      return;
    }
    const name = (r.headers.get("content-disposition") || "").match(/filename="([^"]+)"/);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await r.blob());
    a.download = name ? name[1] : "uebungsblatt.pdf";
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    await ladeLehrplan();
  } finally {
    knopf.disabled = false;
    knopf.textContent = alt;
  }
}

async function setzeWiederholung(i) {
  if (i !== null) {
    const b = lehrplan.klassen[lehrplan.klasse][i];
    if (!window.confirm(`„${b.titel}“ wiederholen? Die Figur übt ihn in den nächsten Sitzungen und kehrt danach von selbst zu „${lehrplan.klassen[lehrplan.klasse][lehrplan.baustein].titel}“ zurück.`)) return;
  }
  const r = await api("POST", "api/eltern/lehrplan/wiederholung", { baustein: i });
  if (r.ok) { melde(i === null ? "Wiederholung beendet." : "Wiederholung eingeplant."); zeigeLehrplanDaten(r.data); }
  else melde(fehlerText(r), true);
}

function zeigeBerichtLehrplan() {
  const d = lehrplan;
  const tb = $("bl-zeilen");
  if (!tb) return;
  tb.replaceChildren();
  $("bl-kopf").textContent = `${d.schulformen[d.schulform].name}, Klasse ${d.klasse}${d.aktiv ? "" : " (Lehrplan ist aus)"}`;
  const STAND = { fertig: "✓ abgeschlossen", aktuell: "● jetzt dran", wiederholung: "↻ Wiederholung", offen: "offen" };
  d.klassen[d.klasse].forEach((_, i) => {
    const { b, e, zustand } = bausteinZustand(i);
    const tr = document.createElement("tr");
    for (const v of [`${i + 1}. ${b.titel}`, STAND[zustand] + (e && e.abgeschlossen ? ` ${datumKurz(e.abgeschlossen)}` : ""),
      e ? String(e.sitzungen) : "0", uebungenText(e), e && e.zuletzt ? datumKurz(e.zuletzt) : "–"]) {
      const td = document.createElement("td");
      td.textContent = v;
      tr.append(td);
    }
    // the same actions as in the Lernweg on the side, without the extra click
    const td = document.createElement("td");
    if (zustand === "wiederholung") {
      const stopp = document.createElement("button");
      stopp.type = "button"; stopp.className = "leise"; stopp.textContent = "Wiederholung beenden";
      stopp.addEventListener("click", () => setzeWiederholung(null));
      td.append(stopp);
    } else if (d.aktiv && (zustand === "fertig" || i < d.baustein)) {  // only what came before: "again"
      const wdh = document.createElement("button");
      wdh.type = "button"; wdh.className = "leise"; wdh.textContent = "Wiederholen";
      wdh.setAttribute("aria-label", `${b.titel} wiederholen`);
      wdh.addEventListener("click", () => setzeWiederholung(i));
      td.append(wdh);
    } else {
      td.textContent = zustand === "aktuell" ? "jetzt dran" : "–";
    }
    tr.append(td);
    tb.append(tr);
  });
}

function zeigeUpdateBereich() {
  const d = lehrplan;
  $("lp-stand-datum").textContent = `Stand der Lehrpläne: ${datumLang(d.stand)}${d.quelle === "aktualisiert" ? " (aktualisiert)" : ""}`;
  $("lp-suchen").hidden = !d.update_moeglich;
  const fb = d.feedback;
  for (const [id, url] of [["lp-feedback", fb.url], ["lp-feedback-mail", fb.mail]]) {
    const el = $(id);
    el.hidden = !url;
    el.href = fb.aktiv && url ? url : "#";
    el.classList.toggle("deaktiviert", !fb.aktiv);
    el.setAttribute("aria-disabled", String(!fb.aktiv));
  }
  $("lp-feedback-text").textContent = fb.aktiv
    ? "Die Lehrpläne sind älter als 12 Monate. Über den Knopf kannst du eine Aktualisierung anfragen (auf GitHub braucht es ein Konto)."
    : "Eine Anfrage nach neuen Lehrplänen ist möglich, sobald der Stand älter als 12 Monate ist.";
}

function zeigeLehrplanDaten(d) {
  lehrplan = d;
  $("lp-aktiv").checked = d.aktiv;
  $("lp-schulform").value = d.schulform;
  fuelleKlassen(d.schulform, d.klasse);
  fuelleBausteine(d.klasse, d.baustein);
  $("lp-vorsprung").checked = d.vorsprung !== false;
  const liste = d.klassen[d.klasse];
  const w = d.wiederholung;
  const b = w ? d.klassen[w.klasse][w.baustein] : liste[d.baustein];
  const s0 = w ? w.schritt : d.schritt;
  const heute = b.anlaesse.slice(s0, s0 + 2).join(" · ");
  $("lp-stand").textContent = !d.aktiv ? "Der Lehrplan ist aus. Die Figur wählt Themen aus ihrer allgemeinen Themenliste."
    : d.check && !w ? `Nächste Sitzung: Reiserückblick auf Klasse ${d.klasse}. ${rueckblickText(d.check)}`
    : `Nächste Sitzung: ${d.schulformen[d.schulform].name}, Klasse ${d.klasse}, ${w ? `Wiederholung${w.klasse !== d.klasse ? ` aus Klasse ${w.klasse}` : ""} von ` : ""}Station ${(w ? w.baustein : d.baustein) + 1}, „${b.titel}“: ${heute}`;
  const reise = [];
  if (d.aktiv && d.klasse > d.schulklasse) reise.push(`Nach dem Reiserückblick von Klasse ${d.schulklasse} von selbst weitergerückt.`);
  if (d.aktiv && d.extratour) reise.push(`Klasse ${d.klasse} geschafft: Extratour auf höherer Stufe, bis du die Klasse erhöhst.`);
  const geschafft = Object.entries(d.geschafft || {}).map(([k, t]) => `Klasse ${k} am ${datumLang(t)}`);
  if (geschafft.length) reise.push(`Reiserückblick geschafft: ${geschafft.join(", ")}.`);
  $("lp-reise").textContent = reise.join(" ");
  zeigeUpdateBereich();
  zeigeRoadmap();
  zeigeBerichtLehrplan();
}

async function ladeLehrplan() {
  const r = await api("GET", "api/eltern/lehrplan");
  if (!r.ok) return;
  lehrplan = r.data;
  const sel = $("lp-schulform");
  sel.replaceChildren();
  for (const [id, f] of Object.entries(lehrplan.schulformen)) sel.append(new Option(f.name, id));
  zeigeLehrplanDaten(lehrplan);
}

$("lp-schulform").addEventListener("change", () => {
  fuelleKlassen($("lp-schulform").value, Number($("lp-klasse").value));
  fuelleBausteine(Number($("lp-klasse").value), 0);
});
$("lp-klasse").addEventListener("change", () => fuelleBausteine(Number($("lp-klasse").value), 0));

$("lp-speichern").addEventListener("click", async () => {
  const body = { aktiv: $("lp-aktiv").checked, schulform: $("lp-schulform").value,
                 klasse: Number($("lp-klasse").value), baustein: Number($("lp-baustein").value),
                 vorsprung: $("lp-vorsprung").checked };
  const r = await api("POST", "api/eltern/lehrplan", body);
  if (r.ok) { melde("Lehrplan gespeichert."); rmGewaehlt = null; zeigeLehrplanDaten(r.data); }
  else melde(fehlerText(r), true);
});

let gefundenerStand = null;
$("lp-suchen").addEventListener("click", async () => {
  const knopf = $("lp-suchen");
  const box = $("lp-update-ergebnis");
  knopf.disabled = true;
  box.hidden = false;
  box.textContent = "Suche läuft …";
  $("lp-uebernehmen").hidden = true;
  const r = await api("GET", "api/eltern/lehrplan/update");
  knopf.disabled = false;
  if (!r.ok) { box.textContent = fehlerText(r); return; }
  box.replaceChildren();
  if (!r.data.neuer) {
    box.textContent = `Die Lehrpläne sind aktuell (Stand ${datumLang(r.data.stand_lokal)}).`;
    return;
  }
  gefundenerStand = r.data.stand_online;
  const p = document.createElement("p");
  p.textContent = `Neuer Stand verfügbar: ${datumLang(r.data.stand_online)} (bisher ${datumLang(r.data.stand_lokal)}).`;
  const ul = document.createElement("ul");
  for (const z of r.data.aenderungen.length ? r.data.aenderungen : ["kleinere Änderungen"]) {
    const li = document.createElement("li");
    li.textContent = z;
    ul.append(li);
  }
  box.append(p, ul);
  $("lp-uebernehmen").hidden = false;
});

$("lp-uebernehmen").addEventListener("click", async () => {
  if (!gefundenerStand) return;
  if (!window.confirm("Neue Lehrpläne übernehmen? Der Fortschritt bleibt erhalten (Stationen mit gleichem Titel).")) return;
  const r = await api("POST", "api/eltern/lehrplan/update", { stand: gefundenerStand });
  if (r.ok) {
    melde("Neue Lehrpläne übernommen.");
    $("lp-uebernehmen").hidden = true;
    $("lp-update-ergebnis").hidden = true;
    zeigeLehrplanDaten(r.data);
  } else melde(fehlerText(r), true);
});

async function ladeSchulstoff() {
  const r = await api("GET", "api/eltern/lernstoff");
  if (!r.ok) return;
  setzeZeilen("vokabeln", r.data.vokabeln.map((v) => (v.de ? `${v.en} = ${v.de}` : v.en)));
  setzeZeilen("themen", r.data.themen);
  setzeZeilen("grammatik", r.data.grammatik.map((g) => (g.hinweis ? `${g.thema} = ${g.hinweis}` : g.thema)));
  $("schulstoff-fehler").textContent = "";
  zaehleSchulstoff();
}

// Reads the three fields; returns the body for the server or an error text (with line number).
function leseSchulstoff() {
  const out = {};
  for (const [id, r] of Object.entries(SCHULSTOFF)) {
    const liste = zeilen(id);
    if (liste.length > r.max) return `${r.name}: höchstens ${r.max} Zeilen (jetzt ${liste.length}).`;
    const teile = liste.map((z) => (r.rechts ? teileZeile(z) : [z, ""]));
    const zuLang = teile.findIndex(([a, b]) => a.length > r.links || b.length > r.rechts);
    if (zuLang >= 0) return `${r.name}, Zeile „${liste[zuLang].slice(0, 30)}…“: zu lang (höchstens ${r.links}${r.rechts ? " + " + r.rechts : ""} Zeichen).`;
    out[id] = teile;
  }
  return {
    vokabeln: out.vokabeln.map(([en, de]) => ({ en, de })),
    themen: out.themen.map(([t]) => t),
    grammatik: out.grammatik.map(([thema, hinweis]) => ({ thema, hinweis })),
  };
}

async function speichereSchulstoff() {
  const body = leseSchulstoff();
  if (typeof body === "string") { $("schulstoff-fehler").textContent = body; melde("Nicht gespeichert.", true); return; }
  $("schulstoff-fehler").textContent = "";
  const r = await api("POST", "api/eltern/lernstoff", body);
  if (r.ok) { melde("Schulstoff gespeichert."); await ladeSchulstoff(); }
  else melde(r.status === 422 ? "Höchstens 2000 Vokabeln, 20 Themen, 10 Grammatikthemen; Einträge bis 80 Zeichen." : fehlerText(r), true);
}
$("schulstoff-speichern").addEventListener("click", speichereSchulstoff);

// Worksheet: downscale in the browser (also drops photo metadata such as GPS), then send once.
// Worksheet image: from the camera (phones and tablets) or from a file. The last choice counts.
let bildDatei = null;
for (const id of ["kamera", "bild"]) {
  $(id).addEventListener("change", () => {
    const f = $(id).files[0];
    if (!f) return;
    bildDatei = f;
    $("bild-name").textContent = id === "kamera" ? "Foto aufgenommen" : f.name;
    $("analysieren").disabled = false;
  });
}

async function verkleinere(datei) {
  const bild = await createImageBitmap(datei);
  const max = 2000;
  const f = Math.min(1, max / Math.max(bild.width, bild.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bild.width * f);
  canvas.height = Math.round(bild.height * f);
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(bild, 0, 0, canvas.width, canvas.height);
  bild.close();
  return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
}

let vorschlag = null;

function vorschlagsGruppe(titel, eintraege, text) {
  if (!eintraege.length) return;
  const box = document.createElement("div");
  box.className = "analyse-gruppe";
  const h = document.createElement("h3");
  h.textContent = titel;
  box.appendChild(h);
  eintraege.forEach((e, i) => {
    const label = document.createElement("label");
    label.className = "vorschlag";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = true;
    cb.dataset.gruppe = titel;
    cb.dataset.index = String(i);
    label.appendChild(cb);
    label.appendChild(document.createTextNode(text(e)));
    box.appendChild(label);
  });
  $("analyse-listen").appendChild(box);
}

const ARTEN = { vokabeln: "Vokabelseite", grammatik: "Grammatikseite", aufgabe: "Aufgabe / Arbeitsblatt", gemischt: "Gemischt", unklar: "Nicht erkannt" };

$("analysieren").addEventListener("click", async () => {
  const datei = bildDatei;
  if (!datei) return;
  $("analysieren").disabled = true;
  melde("Das Bild wird ausgewertet … (bis zu einer Minute)");
  try {
    const blob = await verkleinere(datei);
    const r = await api("POST", "api/eltern/arbeitsblatt", blob, { "Content-Type": "image/jpeg" });
    if (!r.ok) { melde(fehlerText(r), true); return; }
    vorschlag = r.data;
    $("analyse-art").textContent = `Erkannt: ${ARTEN[vorschlag.art] || vorschlag.art}`;
    $("analyse-zusammenfassung").textContent = vorschlag.zusammenfassung;
    $("analyse-listen").replaceChildren();
    vorschlagsGruppe("Vokabeln", vorschlag.vokabeln, (v) => (v.de ? `${v.en} – ${v.de}` : v.en));
    vorschlagsGruppe("Themen", vorschlag.themen, (t) => t);
    vorschlagsGruppe("Grammatik", vorschlag.grammatik, (g) => (g.hinweis ? `${g.thema} – ${g.hinweis}` : g.thema));
    $("analyse").hidden = false;
    $("uebernehmen").disabled = !(vorschlag.vokabeln.length || vorschlag.themen.length || vorschlag.grammatik.length);
    melde("Bitte prüfen und auswählen, was übernommen werden soll.");
  } catch (_) {
    melde("Das Bild konnte nicht gelesen werden.", true);
  } finally {
    $("bild").value = ""; $("kamera").value = ""; bildDatei = null;
    $("bild-name").textContent = "Kein Bild ausgewählt";
    $("analysieren").disabled = true;
  }
});

$("verwerfen").addEventListener("click", () => { vorschlag = null; $("analyse").hidden = true; });

$("uebernehmen").addEventListener("click", async () => {
  if (!vorschlag) return;
  const gewaehlt = (gruppe, liste) => [...document.querySelectorAll(`input[data-gruppe="${gruppe}"]`)]
    .filter((cb) => cb.checked).map((cb) => liste[Number(cb.dataset.index)]);
  const nachOben = (id, neue) => {  // what stands first is practised first: the new page before the old ones
    if (!neue.length) return;
    $(id).value = `${neue.join("\n")}\n${$(id).value}`.trim();
  };
  nachOben("vokabeln", gewaehlt("Vokabeln", vorschlag.vokabeln).map((v) => (v.de ? `${v.en} = ${v.de}` : v.en)));
  nachOben("themen", gewaehlt("Themen", vorschlag.themen));
  nachOben("grammatik", gewaehlt("Grammatik", vorschlag.grammatik).map((g) => (g.hinweis ? `${g.thema} = ${g.hinweis}` : g.thema)));
  zaehleSchulstoff();
  vorschlag = null;
  $("analyse").hidden = true;
  await speichereSchulstoff();
});

// ---------- Charakter ----------

let vorlagen = {};

// Which built-in character the current one is (unchanged), or that it is an own/changed one.
function zeigeAktuell(d) {
  const id = Object.keys(vorlagen).find((k) => ["name", "geschlecht", "beschreibung"].every((f) => String(vorlagen[k][f]).trim() === String(d[f]).trim()));
  if (id) $("ch-vorlage").value = id;
  $("ch-aktuell").textContent = id
    ? `Aktiv: ${vorlagen[id].name} (Standardfigur, unverändert).`
    : `Aktiv: ${d.name} (eigene oder angepasste Figur).`;
}

function zaehleCharakter() { $("ch-zaehler").textContent = String($("ch-text").value.length); }
$("ch-text").addEventListener("input", zaehleCharakter);

async function ladeCharakter() {
  const r = await api("GET", "api/eltern/charakter");
  if (!r.ok) return;
  $("ch-name").value = r.data.name;
  $("ch-geschlecht").value = r.data.geschlecht;
  $("ch-text").value = r.data.beschreibung;
  vorlagen = r.data.vorlagen || {};
  zaehleCharakter();
  zeigeAktuell(r.data);
}

$("ch-speichern").addEventListener("click", async () => {
  const r = await api("POST", "api/eltern/charakter", {
    name: $("ch-name").value.trim(),
    geschlecht: $("ch-geschlecht").value,
    beschreibung: $("ch-text").value,
  });
  if (r.ok) {
    $("ch-text").value = r.data.beschreibung;
    zaehleCharakter();
    zeigeAktuell({ name: $("ch-name").value.trim(), geschlecht: $("ch-geschlecht").value, beschreibung: r.data.beschreibung });
    melde("Gespeichert. Das Gespräch auf der Kinderseite beginnt neu, damit der neue Charakter gilt.");
  }
  else melde(r.status === 422 && !r.data.fehler ? "Name 2 bis 20 Zeichen, Beschreibung 20 bis 2500 Zeichen." : fehlerText(r), true);
});

$("ch-vorlage-setzen").addEventListener("click", async () => {
  const id = $("ch-vorlage").value;
  const name = (vorlagen[id] || {}).name || id;
  if (!window.confirm(`${name} als Figur übernehmen? Ein eigener Name und eine eigene Beschreibung werden dabei ersetzt.`)) return;
  const r = await api("POST", "api/eltern/charakter/standard", { vorlage: id });
  if (r.ok) { melde(`${name} ist jetzt die Figur. Das Gespräch auf der Kinderseite beginnt neu.`); await ladeCharakter(); }
  else melde(fehlerText(r), true);
});

$("rs-los").addEventListener("click", async () => {
  const id = $("rs-vorlage").value;
  const name = (vorlagen[id] || {}).name || id;
  const mitLs = $("rs-lernstand").checked;
  const frage = `${name} als Figur neu beginnen?` + (mitLs
    ? " Die gemeinsame Historie (Lernstand dieses Kindes) wird gelöscht. Das lässt sich nur mit einer Sicherung rückgängig machen."
    : " Der Lernstand bleibt.");
  if (!window.confirm(frage)) return;
  const r = await api("POST", "api/eltern/figur/zuruecksetzen", { vorlage: id, lernstand: mitLs });
  if (r.ok) {
    melde(`Zurückgesetzt: ${name}${mitLs ? " ohne gemeinsame Historie" : ""}. Das Gespräch auf der Kinderseite beginnt neu.`);
    await ladeCharakter();
  } else melde(fehlerText(r), true);
});

// ---------- Start ----------

(async () => {
  const r = await api("GET", "api/eltern/status");
  if (!r.data.eingerichtet) {
    zeigePanel("einrichtung");
    $("neu-pin1").focus();
    return;
  }
  if (r.data.angemeldet) await zeigeBereich();
  else zeigeAnmeldung();
})();
