"use strict";
// "So bleibst du sicher": fixed text from the server with the name of the child's figure.
// Nothing is sent about the child; opening the page is not counted.

const inhalt = document.getElementById("sicher-inhalt");
const statusZeile = document.getElementById("sicher-status");

async function laden() {
  try {
    const r = await fetch("api/sicher", { cache: "no-store" });
    if (!r.ok) throw new Error(String(r.status));
    const d = await r.json();
    document.getElementById("sicher-bild").src = d.geschlecht === "junge"
      ? "static/bilder/figur_portrait_aaron.svg" : "static/bilder/figur_portrait_emily.svg";
    d.abschnitte.forEach((a) => {
      const karte = document.createElement("section");
      karte.className = "sicher-karte";
      const h = document.createElement("h2");
      h.textContent = a.titel;
      karte.append(h);
      a.absaetze.forEach((t) => {
        const p = document.createElement("p");
        // **bold** in the fixed text; always as text, never as HTML
        t.split("**").forEach((teil, i) => {
          const el = document.createElement(i % 2 ? "strong" : "span");
          el.textContent = teil;
          if (teil) p.append(el);
        });
        karte.append(p);
      });
      inhalt.append(karte);
    });
  } catch (_) {
    statusZeile.textContent = "Die Seite lädt gerade nicht. Versuch es gleich noch einmal.";
  }
}

laden();
