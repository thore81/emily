"use strict";
// Parents' area. All text is inserted with textContent; nothing from the server is parsed as HTML.

const $ = (id) => document.getElementById(id);
const meldung = $("meldung");

async function api(method, url, body, headers) {
  const opt = { method, credentials: "same-origin", headers: headers || {} };
  if (body !== undefined) {
    if (body instanceof Blob) opt.body = body;
    else { opt.body = JSON.stringify(body); opt.headers["Content-Type"] = "application/json"; }
  }
  const r = await fetch(url, opt);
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
  $("abmelden").hidden = id !== "bereich";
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
  await ladeUebersicht();
  await ladeLehrplan();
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

const laden = { uebersicht: ladeUebersicht, bericht: ladeBericht, schulstoff: ladeSchulstoff, charakter: ladeCharakter,
  einstellungen: ladeUebersicht, lernstand: ladeUebersicht };

document.querySelectorAll("[data-reiter]").forEach((knopf) => {
  knopf.addEventListener("click", async () => {
    const ziel = knopf.dataset.reiter;
    document.querySelectorAll("[data-reiter]").forEach((k) => k.classList.toggle("aktiv", k === knopf));
    document.querySelectorAll(".reiter-inhalt").forEach((s) => { s.hidden = s.id !== ziel; });
    meldung.textContent = "";
    await laden[ziel]();
  });
});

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

async function ladeUebersicht() {
  const r = await api("GET", "api/eltern/uebersicht");
  if (!r.ok) return;
  const d = r.data;
  zeigeVersion(d.version);
  const limit = d.limit_heute === null ? "kein Limit (Ausnahme)" : `${d.limit_heute} Minuten`;
  $("heute-text").textContent = `Heute genutzt: ${d.minuten_heute} Minuten. Tageslimit: ${limit}.`;
  $("ausnahme").checked = d.ausnahme_heute;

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
    tbody.appendChild(tr);
    zeilen += 1;
  }
  $("keine-tage").hidden = zeilen > 0;

  const w = d.wiederholung || { gesamt: 0 };
  $("wdh-text").textContent = w.gesamt
    ? `${w.gesamt} Einträge, davon ${w.gefestigt} gefestigt. Heute fällig: ${w.faellig}.`
    : "Noch nichts zum Wiederholen. Die Einträge entstehen mit den ersten Übungen.";
  $("wdh-schwach").hidden = !(w.schwach && w.schwach.length);
  $("wdh-schwach").textContent = (w.schwach || []).length
    ? "Braucht noch Übung: " + w.schwach.map((x) => `${x.inhalt} (${x.art === "vokabel" ? "Wort" : "Grammatik"})`).join(", ")
    : "";

  const e = d.einstellungen;
  $("limit").value = e.tageslimit_min;
  $("untertitel").checked = !!e.untertitel_standard;
  $("stt-modell").value = e.stt_modell || "small";
  $("modell-standard").textContent = `Standard aus .env (${e.modell_standard || "–"})`;
  $("modell").value = e.modell || "";
  $("wort-einzeln").checked = e.wort_einzeln !== false;
  $("wortliste").checked = e.wortliste !== false;
  $("abfrage-anzahl").value = e.abfrage_anzahl || 20;
  $("orte").value = (e.ortsliste || []).join("\n");
  $("sperre").value = (e.sperrliste || []).join("\n");

  const ul = $("adressen");
  ul.replaceChildren();
  (d.adressen || []).forEach((url) => {
    const li = document.createElement("li");
    const a = document.createElement("a");
    a.href = url; a.textContent = url;
    li.appendChild(a); ul.appendChild(li);
  });
  await ladeSchluessel();

  $("stufe").textContent = d.stufe || "noch keine";
  $("lernstand-json").textContent = d.lernstand ? JSON.stringify(d.lernstand, null, 2) : "Noch kein Lernstand gespeichert.";
}

$("ausnahme").addEventListener("change", async () => {
  const r = await api("POST", "api/eltern/ausnahme", { heute: $("ausnahme").checked });
  if (r.ok) { melde($("ausnahme").checked ? "Heute gilt kein Zeitlimit." : "Das Tageslimit gilt wieder."); await ladeUebersicht(); }
  else melde(fehlerText(r), true);
});

$("demo").addEventListener("click", async () => {
  const r = await api("POST", "api/eltern/demo", {});
  if (r.ok) window.location.href = "./";
  else melde(fehlerText(r), true);
});

const zeilenListe = (text) => text.split("\n").map((s) => s.trim()).filter(Boolean);

$("einstellungen-speichern").addEventListener("click", async () => {
  const r = await api("POST", "api/eltern/einstellungen", {
    tageslimit_min: Number($("limit").value),
    untertitel_standard: $("untertitel").checked,
    stt_modell: $("stt-modell").value,
    modell: $("modell").value || null,
    wort_einzeln: $("wort-einzeln").checked,
    wortliste: $("wortliste").checked,
    abfrage_anzahl: Number($("abfrage-anzahl").value),
    ortsliste: zeilenListe($("orte").value),
    sperrliste: zeilenListe($("sperre").value),
  });
  if (r.ok) { melde("Einstellungen gespeichert."); await ladeUebersicht(); }
  else melde(r.status === 422 ? "Tageslimit 1 bis 30 Minuten, Abfrage 5 bis 50 Wörter, höchstens 30 Orte und 50 Namen." : fehlerText(r), true);
});

$("lernstand-loeschen").addEventListener("click", async () => {
  if (!window.confirm("Lernstand wirklich löschen? Das lässt sich nicht rückgängig machen.")) return;
  const r = await api("POST", "api/eltern/lernstand/loeschen", {});
  if (r.ok) { melde("Lernstand gelöscht."); await ladeUebersicht(); }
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
  if (datei.size > 2 * 1024 * 1024) { $("ls-fehler").textContent = "Die Datei ist zu groß (höchstens 2 MB)."; return; }
  if (!window.confirm("Lernstand einspielen? Der aktuelle Lernstand wird durch die Datei ersetzt.")) return;
  const r = await api("POST", "api/eltern/lernstand/import", datei, { "Content-Type": "application/json" });
  if (r.ok) {
    $("ls-datei").value = "";
    $("ls-datei-name").textContent = "Keine Datei ausgewählt";
    $("ls-import").disabled = true;
    $("ls-fehler").textContent = "";
    melde(`Lernstand eingespielt: ${r.data.sitzungen} Sitzungen. Das Gespräch auf der Kinderseite beginnt neu.`);
    await ladeUebersicht();
  } else {
    $("ls-fehler").textContent = fehlerText(r);
  }
});

// ---------- Claude-API-Schlüssel ----------

function zeigeSchluessel(d) {
  const quelle = { elternbereich: "im Elternbereich gespeichert", env: "aus der Datei .env" }[d.quelle];
  $("key-status").textContent = d.quelle
    ? `Schlüssel …${d.ende}, ${quelle}.` + (d.bereit ? "" : " Die Verbindung zur Claude API ist nicht bereit.")
    : "Es ist noch kein Schlüssel hinterlegt. Ohne Schlüssel kann Emily nicht antworten.";
  $("key-status").classList.toggle("warnung", !d.quelle || !d.bereit);
  $("key-loeschen").hidden = d.quelle !== "elternbereich";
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
  if (datei.size > 2 * 1024 * 1024) { $("sicherung-fehler").textContent = "Die Datei ist zu groß (höchstens 2 MB)."; return; }
  if (!window.confirm("Sicherung einspielen? Einstellungen, Charakter, Schulstoff und Lernstand werden durch die Datei ersetzt.")) return;
  const r = await api("POST", "api/eltern/sicherung", datei, { "Content-Type": "application/json" });
  if (r.ok) {
    $("sicherung-datei").value = "";
    $("sicherung-name").textContent = "Keine Datei ausgewählt";
    $("sicherung-einspielen").disabled = true;
    $("sicherung-fehler").textContent = "";
    melde(`Sicherung eingespielt: ${r.data.name}, ${r.data.sitzungen} Sitzungen im Lernstand.`);
    await zeigeBereich();
  } else {
    $("sicherung-fehler").textContent = fehlerText(r);
  }
});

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

// ---------- Vokabelbuch ----------

function zeigeVokabelbuch(vb) {
  const tbody = $("vb-tabelle");
  tbody.replaceChildren();
  const zeile = (w, sicher) => {
    const tr = document.createElement("tr");
    for (const t of [w.en, w.de, sicher ? "sitzt" : `an ${w.tage} von ${vb.noetig} Tagen richtig`]) {
      const td = document.createElement("td"); td.textContent = t; tr.appendChild(td);
    }
    const td = document.createElement("td");
    if (sicher) {
      const b = document.createElement("button");
      b.className = "leise"; b.type = "button"; b.textContent = "wieder üben";
      b.addEventListener("click", () => vokabelAktion("aufnehmen", w.en));
      td.appendChild(b);
    }
    const x = document.createElement("button");
    x.className = "leise"; x.type = "button"; x.textContent = "entfernen";
    x.addEventListener("click", () => vokabelAktion("entfernen", w.en));
    td.appendChild(x);
    tr.appendChild(td);
    tbody.appendChild(tr);
  };
  vb.ueben.forEach((w) => zeile(w, false));
  vb.sicher.forEach((w) => zeile(w, true));
  $("vb-leer").hidden = vb.ueben.length + vb.sicher.length > 0;
}

async function ladeVokabelbuch() {
  const r = await api("GET", "api/eltern/vokabelbuch");
  if (r.ok) zeigeVokabelbuch(r.data);
}

async function vokabelAktion(was, en, de) {
  const r = await api("POST", `api/eltern/vokabelbuch/${was}`, de === undefined ? { en } : { en, de });
  if (!r.ok) { melde(fehlerText(r), true); return false; }
  zeigeVokabelbuch(r.data);
  return true;
}

$("vb-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const en = $("vb-en").value.trim(), de = $("vb-de").value.trim();
  if (!en || !de) { melde("Bitte das englische Wort und die deutsche Bedeutung eingeben.", true); return; }
  if (await vokabelAktion("aufnehmen", en, de)) { $("vb-en").value = ""; $("vb-de").value = ""; melde("Wort aufgenommen."); }
});

// ---------- Vokabel-Abfrage ----------

function zeigeAbfrage(d) {
  const tbody = $("abf-tabelle");
  tbody.replaceChildren();
  for (const w of d.woerter) {
    const tr = document.createElement("tr");
    const stand = w.gelernt ? "gelernt" : `${w.richtig} von ${d.gelernt_ab} richtig`;
    for (const t of [w.en, w.de, w.falsch ? `${stand}, ${w.falsch}× nicht gewusst` : stand]) {
      const td = document.createElement("td"); td.textContent = t; tr.appendChild(td);
    }
    const td = document.createElement("td");
    const b = document.createElement("button");
    b.className = "leise"; b.type = "button"; b.textContent = "neu beginnen";
    b.title = "Zählt wieder als nicht gelernt";
    b.addEventListener("click", async () => {
      const r = await api("POST", "api/eltern/abfrage/zuruecksetzen", { en: w.en });
      if (r.ok) zeigeAbfrage(r.data); else melde(fehlerText(r), true);
    });
    td.appendChild(b);
    tr.appendChild(td);
    tbody.appendChild(tr);
  }
  $("abf-leer").hidden = d.woerter.length > 0;
}

async function ladeAbfrage() {
  const r = await api("GET", "api/eltern/abfrage");
  if (r.ok) zeigeAbfrage(r.data);
}

async function ladeBericht() {
  await ladeLehrplan();
  await ladeVokabelbuch();
  await ladeAbfrage();
  const r = await api("GET", "api/eltern/bericht");
  if (!r.ok) return;
  const d = r.data;
  $("b-stufe").textContent = d.stufe || "noch keine (wird nach der ersten Sitzung eingeschätzt)";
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

  const tw = $("b-woerter");
  tw.replaceChildren();
  d.neue_woerter.forEach((w) => zeile(tw, [w.wort, w.verstanden, String(w.mal), datumKurz(w.zuletzt)]));
  $("b-keine-woerter").hidden = d.neue_woerter.length > 0;
  $("b-wiederholen").textContent = d.wiederholen.length ? d.wiederholen.join(", ") : "–";

  punkte($("b-hilfe"), d.hilfe.map((h) => (h.mal > 1 ? `${h.bereich} (${h.mal}×)` : h.bereich)));
  $("b-fehler").textContent = d.wiederkehrende_fehler.length ? d.wiederkehrende_fehler.join(", ") : "–";

  const ts = $("b-sitzungen");
  ts.replaceChildren();
  d.sitzungen.forEach((s) => zeile(ts, [datumKurz(s.datum), String(s.dauer_min ?? "–"), (s.themen || []).join(", "),
    s.verstaendnis || "–", s.antwortlaenge || "–", s.deutschanteil || "–", s.selbstkorrektur || "–"]));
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
  vokabeln: { max: 80, links: 80, rechts: 80, name: "Vokabeln" },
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

function fuelleSchulklassen(schulform, schulklasse) {
  const sel = $("lp-schulklasse");
  sel.replaceChildren();
  const ks = lehrplan.schulformen[schulform].klassen;
  for (const k of ks) sel.append(new Option(`Klasse ${k}`, String(k)));
  sel.value = String(ks.includes(schulklasse) ? schulklasse : ks[0]);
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
  $("lp-liste-titel").textContent = `Alle Bausteine von Klasse ${klasse} ansehen`;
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
  $("rm-zahl").textContent = `${fertig} von ${liste.length} Bausteinen abgeschlossen`;
  $("rm-fuellung").style.width = `${Math.round((fertig / liste.length) * 100)}%`;
  const w = d.wiederholung;
  $("rm-wdh").hidden = !w;
  if (w) $("rm-wdh").textContent = `Wiederholung läuft: „${d.klassen[w.klasse][w.baustein].titel}“${w.klasse !== d.klasse ? ` (Etappe ${w.klasse})` : ""}. Danach geht es mit „${liste[d.baustein].titel}“ weiter.`;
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
    const r = await fetch(`api/eltern/lehrplan/blatt?klasse=${lehrplan.klasse}&baustein=${i}${neu ? "&neu=1" : ""}`, { credentials: "same-origin" });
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
  fuelleSchulklassen(d.schulform, d.schulklasse);
  fuelleBausteine(d.klasse, d.baustein);
  $("lp-vorsprung").checked = d.vorsprung !== false;
  const liste = d.klassen[d.klasse];
  const w = d.wiederholung;
  const b = w ? d.klassen[w.klasse][w.baustein] : liste[d.baustein];
  const s0 = w ? w.schritt : d.schritt;
  const heute = b.anlaesse.slice(s0, s0 + 2).join(" · ");
  $("lp-stand").textContent = !d.aktiv ? "Der Lehrplan ist aus. Die Figur wählt Themen aus ihrer allgemeinen Themenliste."
    : d.check && !w ? `Nächste Sitzung: Reiserückblick auf Etappe ${d.klasse}. ${rueckblickText(d.check)}`
    : `Nächste Sitzung: ${d.schulformen[d.schulform].name}, Klasse ${d.klasse}, ${w ? `Wiederholung${w.klasse !== d.klasse ? ` aus Etappe ${w.klasse}` : ""} von ` : ""}Baustein ${(w ? w.baustein : d.baustein) + 1}, „${b.titel}“: ${heute}`;
  const reise = [];
  if (d.aktiv && d.klasse > d.schulklasse) reise.push(`Die Reise ist ${d.klasse - d.schulklasse} Schuljahr vor der Schule.`);
  if (d.aktiv && d.extratour) reise.push("Etappe geschafft: Extratour auf höherer Stufe.");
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
  fuelleSchulklassen($("lp-schulform").value, Number($("lp-schulklasse").value));
  fuelleBausteine(Number($("lp-klasse").value), 0);
});
$("lp-klasse").addEventListener("change", () => fuelleBausteine(Number($("lp-klasse").value), 0));

$("lp-speichern").addEventListener("click", async () => {
  const body = { aktiv: $("lp-aktiv").checked, schulform: $("lp-schulform").value,
                 klasse: Number($("lp-klasse").value), baustein: Number($("lp-baustein").value),
                 schulklasse: Number($("lp-schulklasse").value), vorsprung: $("lp-vorsprung").checked };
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
  if (!window.confirm("Neue Lehrpläne übernehmen? Der Fortschritt bleibt erhalten (Bausteine mit gleichem Titel).")) return;
  const r = await api("POST", "api/eltern/lehrplan/update", { stand: gefundenerStand });
  if (r.ok) {
    melde("Neue Lehrpläne übernommen.");
    $("lp-uebernehmen").hidden = true;
    $("lp-update-ergebnis").hidden = true;
    zeigeLehrplanDaten(r.data);
  } else melde(fehlerText(r), true);
});

async function ladeSchulstoff() {
  await ladeLehrplan();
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
  else melde(r.status === 422 ? "Höchstens 80 Vokabeln, 20 Themen, 10 Grammatikthemen; Einträge bis 80 Zeichen." : fehlerText(r), true);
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
  const anhaengen = (id, neue) => {
    if (!neue.length) return;
    const alt = $(id).value.replace(/\s+$/, "");
    $(id).value = (alt ? alt + "\n" : "") + neue.join("\n");
  };
  anhaengen("vokabeln", gewaehlt("Vokabeln", vorschlag.vokabeln).map((v) => (v.de ? `${v.en} = ${v.de}` : v.en)));
  anhaengen("themen", gewaehlt("Themen", vorschlag.themen));
  anhaengen("grammatik", gewaehlt("Grammatik", vorschlag.grammatik).map((g) => (g.hinweis ? `${g.thema} = ${g.hinweis}` : g.thema)));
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
    ? " Die gemeinsame Historie (Lernstand) wird gelöscht. Das lässt sich nur mit einer exportierten Datei rückgängig machen."
    : " Der Lernstand bleibt.");
  if (!window.confirm(frage)) return;
  const r = await api("POST", "api/eltern/figur/zuruecksetzen", { vorlage: id, lernstand: mitLs });
  if (r.ok) {
    melde(`Zurückgesetzt: ${name}${mitLs ? " ohne gemeinsame Historie" : ""}. Das Gespräch auf der Kinderseite beginnt neu.`);
    await ladeCharakter();
    await ladeUebersicht();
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
