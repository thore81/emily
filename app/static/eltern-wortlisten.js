"use strict";
// Parents' area: the level lists A1 to C2 (Familie) and the word file of the Schulstoff. Uses the helpers of eltern.js
// ($, api, melde, fehlerText). All text is inserted with textContent.

const WL_ARTEN = { noun: "Nomen", verb: "Verb", adjective: "Adjektiv", adverb: "Adverb", pronoun: "Pronomen",
  determiner: "Begleiter", preposition: "Präposition", conjunction: "Konjunktion", number: "Zahl",
  interjection: "Ausruf", phrase: "Wendung", unbestimmt: "ohne Angabe" };
const WL_ZUSTAND = { aktiv: "aktiv", ohne_bedeutung: "Bedeutung fehlt", aus: "abgeschaltet", gesperrt: "gesperrt, bis du es freigibst" };
const WL_SPALTEN = { wort: "Wort", wortart: "Wortart", de: "Bedeutung", stufe: "Stufe", thema: "Thema", zustand: "Stand" };
const WL_FILTER = { "": "alle", aktiv: "aktiv", gesperrt: "gesperrt", aus: "abgeschaltet", ohne_bedeutung: "ohne Bedeutung" };
const DATEI_MAX = 1024 * 1024;

function neu(tag, text, klasse) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (klasse) e.className = klasse;
  return e;
}

function leiserKnopf(text, titel, aktion) {
  const b = neu("button", text, "leise");
  b.type = "button"; b.title = titel;
  b.addEventListener("click", aktion);
  return b;
}

const woerterZahl = (n) => `${n} ${n === 1 ? "Wort" : "Wörter"}`;

// ---------- the lists ----------

// One table with pages of entries. quelle() gives the address parameters of this table.
function wlTabelle(quelle) {
  const box = neu("div", undefined, "wl-tabelle");
  const rahmen = neu("div", undefined, "tabelle-rahmen");
  const tabelle = neu("table"), kopf = neu("tr"), tbody = neu("tbody"), thead = neu("thead");
  let sortiert = "stufe", absteigend = false;  // as delivered: by level, then by word
  for (const [spalte, name] of Object.entries(WL_SPALTEN)) {
    const th = neu("th"), b = neu("button", name, "wl-sortieren");
    b.type = "button"; b.title = `Nach „${name}“ sortieren`;
    b.addEventListener("click", () => {
      absteigend = sortiert === spalte && !absteigend;
      sortiert = spalte;
      for (const x of kopf.children) x.removeAttribute("aria-sort");
      th.setAttribute("aria-sort", absteigend ? "descending" : "ascending");
      lade();
    });
    th.appendChild(b);
    kopf.appendChild(th);
  }
  kopf.appendChild(neu("th"));
  thead.appendChild(kopf);
  tabelle.append(thead, tbody);
  rahmen.appendChild(tabelle);
  const leer = neu("p", "Keine Wörter.", "leise-text");
  const mehr = leiserKnopf("Mehr anzeigen", "Die nächsten Wörter laden", () => lade(tbody.children.length));
  box.append(rahmen, leer, mehr);
  let anfrage = 0;  // only the latest request may fill the table

  async function lade(ab = 0) {
    const nr = ++anfrage;
    const r = await api("GET", `api/eltern/wortlisten/eintraege?${new URLSearchParams({ ...quelle(), sortiert, absteigend, ab })}`);
    if (nr !== anfrage) return;
    if (!r.ok) { melde(fehlerText(r), true); return; }
    if (!ab) tbody.replaceChildren();
    r.data.eintraege.forEach((e) => tbody.appendChild(wlZeile(e)));
    rahmen.hidden = !r.data.gesamt;
    leer.hidden = r.data.gesamt > 0;
    mehr.hidden = tbody.children.length >= r.data.gesamt;
    mehr.textContent = `Mehr anzeigen (${tbody.children.length} von ${r.data.gesamt})`;
  }
  return { box, lade };
}

function wlZeile(e) {
  const tr = neu("tr");
  if (e.zustand !== "aktiv") tr.className = "wl-inaktiv";
  for (const t of [e.wort, WL_ARTEN[e.wortart] || e.wortart, e.de || "–", e.stufe || "–", e.thema || "–", WL_ZUSTAND[e.zustand]]) {
    tr.appendChild(neu("td", t));
  }
  const td = neu("td", undefined, "wl-knoepfe");
  if (e.zustand !== "gesperrt") {
    td.appendChild(leiserKnopf("Ändern", `„${e.wort}“ ändern`, () => wlBearbeiten(e)));
    const aus = e.zustand === "aus";
    td.appendChild(leiserKnopf(aus ? "Einschalten" : "Abschalten", aus ? "Das Wort gilt wieder" : "Das Wort bleibt in der Liste, wird aber nicht benutzt",
      () => wlSenden("eintrag", { wort: e.wort, wortart: e.wortart, aus: !aus }, aus ? "Eingeschaltet." : "Abgeschaltet.")));
  } else {
    td.appendChild(leiserKnopf("Freigeben", "Der Filter hält das Wort für ungeeignet für Kinder. Du entscheidest.",
      () => wlSenden("eintrag", { wort: e.wort, wortart: e.wortart, frei: true }, "Freigegeben.")));
  }
  if (e.angepasst) {
    const eigen = e.quelle === "eigene";
    td.appendChild(leiserKnopf(eigen ? "Löschen" : "Zurücksetzen", eigen ? "Dein eigenes Wort löschen" : "Deine Änderung verwerfen, es gilt wieder die geladene Liste", () => {
      if (eigen && !window.confirm(`„${e.wort}“ aus deiner Liste löschen?`)) return;
      wlSenden("zuruecksetzen", { wort: e.wort, wortart: e.wortart }, eigen ? "Gelöscht." : "Zurückgesetzt.");
    }));
  }
  tr.appendChild(td);
  return tr;
}

async function wlSenden(was, body, text) {
  const r = await api("POST", `api/eltern/wortlisten/${was}`, body);
  if (!r.ok) { melde(fehlerText(r), true); return false; }
  melde(text);
  await ladeWortlisten();
  return true;
}

const wlStufen = new Map();  // level -> { details, name, zahl, tabelle }
// Search and state work together, across all levels.
const wlSuche = wlTabelle(() => ({ suche: $("wl-suche").value.trim(), ...($("wl-stand").value && { zustand: $("wl-stand").value }) }));
$("wl-treffer").appendChild(wlSuche.box);

function wlStufe(s) {
  const details = neu("details", undefined, "wl-stufe"), summary = neu("summary");
  const name = neu("strong", s.name), zahl = neu("span", "", "leise-text");
  summary.append(name, zahl);
  const tabelle = wlTabelle(() => ({ stufe: s.stufe }));
  details.append(summary, tabelle.box);
  details.addEventListener("toggle", () => { if (details.open) tabelle.lade(); });
  $("wl-stufen").appendChild(details);
  const teile = { details, zahl, tabelle };
  wlStufen.set(s.stufe, teile);
  return teile;
}

async function ladeWortlisten() {
  const r = await api("GET", "api/eltern/wortlisten");
  if (!r.ok) { melde(fehlerText(r), true); return; }
  const gewaehlt = $("wl-stand").value;
  $("wl-stand").replaceChildren(...Object.entries(WL_FILTER).map(([wert, name]) => {
    const n = r.data.stufen.reduce((summe, s) => summe + s[wert || "gesamt"], 0);
    return new Option(`${name} (${n})`, wert);
  }));
  $("wl-stand").value = gewaehlt;
  for (const s of r.data.stufen) {
    const t = wlStufen.get(s.stufe) || wlStufe(s);
    const teile = s.gesamt ? [woerterZahl(s.gesamt), `${s.aktiv} aktiv`] : ["leer"];
    if (s.ohne_bedeutung) teile.push(`${s.ohne_bedeutung} ohne Bedeutung`);
    if (s.aus) teile.push(`${s.aus} abgeschaltet`);
    if (s.gesperrt) teile.push(`${s.gesperrt} gesperrt`);
    t.zahl.textContent = teile.join(", ");
    t.details.hidden = s.stufe === "ohne" && !s.gesamt;
    if (t.details.open) await t.tabelle.lade();
  }
  $("wl-quellen").replaceChildren(...r.data.quellen.map((q) => neu("li",
    `${q.name} ${q.version} (${q.stufen[0]} bis ${q.stufen[q.stufen.length - 1]}): `
    + (q.geladen ? `${woerterZahl(q.geladen.eintraege)}, geladen am ${datumLang(q.geladen.stand)}. ` : "noch nicht geladen. ") + q.lizenz)));
  await wlSuchen();
}

async function wlSuchen() {
  const aktiv = Boolean($("wl-suche").value.trim() || $("wl-stand").value);
  $("wl-treffer").hidden = !aktiv;
  $("wl-stufen").hidden = aktiv;
  if (aktiv) await wlSuche.lade();
}
let wlWarte = 0;
$("wl-stand").addEventListener("change", wlSuchen);
$("wl-suche").addEventListener("input", () => { clearTimeout(wlWarte); wlWarte = setTimeout(wlSuchen, 250); });

// ---------- one word ----------

Object.entries(WL_ARTEN).forEach(([wert, name]) => {
  const o = neu("option", name); o.value = wert; $("wl-wortart").appendChild(o);
});
$("wl-wortart").value = "noun";

function wlFormular(e) {
  $("wl-form-titel").textContent = e ? `„${e.wort}“ ändern` : "Wort hinzufügen";
  $("wl-wort").value = e ? e.wort : "";
  $("wl-wort").readOnly = Boolean(e);
  $("wl-wortart").value = e ? e.wortart : "noun";
  $("wl-wortart").disabled = Boolean(e);
  if (e) $("wl-stufe").value = e.stufe;
  $("wl-de").value = e ? e.de : "";
  $("wl-thema").value = e ? e.thema : "";
  $("wl-speichern").textContent = e ? "Änderung speichern" : "Hinzufügen";
  $("wl-abbrechen").hidden = !e;
  $("wl-form-fehler").textContent = "";
}

function wlBearbeiten(e) {
  wlFormular(e);
  $("wl-form").scrollIntoView({ block: "center" });
  $("wl-de").focus();
}
$("wl-abbrechen").addEventListener("click", () => wlFormular(null));

$("wl-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const r = await api("POST", "api/eltern/wortlisten/eintrag", { wort: $("wl-wort").value, wortart: $("wl-wortart").value,
    stufe: $("wl-stufe").value, de: $("wl-de").value, thema: $("wl-thema").value });
  if (!r.ok) { $("wl-form-fehler").textContent = fehlerText(r); return; }
  wlFormular(null);
  melde(["Gespeichert.", r.data.hinweis].filter(Boolean).join(" "));
  await ladeWortlisten();
});

// ---------- word files (level lists and Schulstoff) ----------

async function alsBase64(datei) {
  const bytes = new Uint8Array(await datei.arrayBuffer());
  let text = "";
  for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(text);
}

const BERICHT_TEILE = { neu: "Neu", geaendert: "Geändert", abgeschaltet: "Abgeschaltet", entfernt: "Entfernt",
  fehler: "Fehler (diese Zeilen werden nicht übernommen)", hinweise: "Hinweise" };

function zeigeVorschau(box, d) {
  box.replaceChildren();
  for (const [teil, titel] of Object.entries(BERICHT_TEILE)) {
    const liste = d[teil] || [];
    if (!liste.length) continue;
    const details = neu("details", undefined, "mehr");
    details.open = teil === "fehler" || liste.length <= 10;
    details.appendChild(neu("summary", `${titel}: ${d.anzahl[teil]}`));
    const ul = neu("ul", undefined, "liste-text");
    liste.forEach((e) => ul.appendChild(neu("li", e.zeile ? `Zeile ${e.zeile}: ${e.text}`
      : [e.wort, e.wortart && WL_ARTEN[e.wortart], e.stufe, e.de].filter(Boolean).join(" · "))));
    if (d.anzahl[teil] > liste.length) ul.appendChild(neu("li", `… und ${d.anzahl[teil] - liste.length} weitere`));
    details.appendChild(ul);
    box.appendChild(details);
  }
  if (d.unveraendert) box.appendChild(neu("p", `${woerterZahl(d.unveraendert)} unverändert.`, "leise-text"));
}

// p: prefix of the ids; url: where the file goes; zusatz(): more fields; fertig(): after taking it over
function dateiKarte(p, url, zusatz, fertig) {
  let inhalt = null;
  const zu = () => { inhalt = null; $(`${p}-vorschau`).hidden = true; $(`${p}-datei-name`).textContent = "Keine Datei ausgewählt"; };
  async function senden(uebernehmen) {
    $(`${p}-datei-fehler`).textContent = "";
    $(`${p}-uebernehmen`).disabled = true;
    const r = await api("POST", url, { daten: inhalt, uebernehmen, ...zusatz() });
    if (!r.ok) { zu(); $(`${p}-datei-fehler`).textContent = fehlerText(r); return; }
    if (uebernehmen) { zu(); melde("Wörter übernommen."); await fertig(); return; }
    zeigeVorschau($(`${p}-bericht`), r.data);
    const n = ["neu", "geaendert", "abgeschaltet", "entfernt"].reduce((s, x) => s + (r.data.anzahl[x] || 0), 0);
    $(`${p}-uebernehmen`).disabled = !n;
    $(`${p}-uebernehmen`).textContent = n ? `${woerterZahl(n)} übernehmen` : "Nichts zu übernehmen";
    $(`${p}-vorschau`).hidden = false;
  }
  $(`${p}-datei`).addEventListener("change", async () => {
    const f = $(`${p}-datei`).files[0];
    if (!f) return;
    zu();
    $(`${p}-datei-name`).textContent = f.name;
    if (f.size > DATEI_MAX) { $(`${p}-datei-fehler`).textContent = "Die Datei ist zu groß (höchstens 1 MB)."; return; }
    inhalt = await alsBase64(f);
    $(`${p}-datei`).value = "";
    await senden(false);
  });
  $(`${p}-uebernehmen`).addEventListener("click", () => senden(true));
  $(`${p}-verwerfen`).addEventListener("click", zu);
  return { neuPruefen: () => { if (inhalt) senden(false); } };
}

const wlDatei = dateiKarte("wl", "api/eltern/wortlisten/datei", () => ({ stufe: $("wl-datei-stufe").value }), ladeWortlisten);
$("wl-datei-stufe").addEventListener("change", wlDatei.neuPruefen);
dateiKarte("sl", "api/eltern/lernstoff/datei", () => ({}), ladeSchulstoff);
