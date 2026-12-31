// Schmale Leiste, die über Softdent liegen bleibt (Document Picture-in-Picture, Chrome und Edge ab 116).
// Dasselbe Programm wie das Hauptfenster, nur eine zweite Ansicht auf denselben Zustand.
import { badge, dauer, h, knopf, uhrzeit } from "./dom.js";
import { inArbeit, uebergeben, wartetAufEinfuegen } from "./eintrag.js";
import * as m from "./modell.js";
import { z } from "./modell.js";
import { tastenAn } from "./tasten.js";

const AUTO = "chairside.leiste";
export const leisteMoeglich = "documentPictureInPicture" in window;
export const leisteAuto = {
  get: () => localStorage.getItem(AUTO) !== "aus",
  set: (an) => localStorage.setItem(AUTO, an ? "an" : "aus"),
};

const BREITE = 500, HOEHE = 76;

let fenster = null;
let teile = null;
export const leisteOffen = () => Boolean(fenster);

/** Muss direkt aus einem Klick oder Tastendruck kommen. */
export async function leisteZeigen() {
  if (!leisteMoeglich || fenster) return;
  try {
    const w = await documentPictureInPicture.requestWindow({ width: BREITE, height: HOEHE });
    fenster = w;
    w.document.documentElement.lang = "de";
    w.document.documentElement.translate = false;
    w.document.title = "Chairside";
    const css = w.document.createElement("link");
    css.rel = "stylesheet";
    css.href = new URL("../stil.css", import.meta.url).href;
    w.document.head.append(css);
    w.document.body.className = "leiste";
    tastenAn(w.document, { inLeiste: true });
    // Öffnet der Browser die Leiste viel zu groß, macht sie der erste Klick darin klein (früher erlaubt er es nicht)
    if (w.innerHeight > 3 * HOEHE) {
      w.addEventListener("click", () => w.resizeTo(BREITE + w.outerWidth - w.innerWidth, HOEHE + w.outerHeight - w.innerHeight), { once: true });
    }
    w.addEventListener("pagehide", () => { fenster = teile = null; m.beobachteMelden(); });
    leisteZeichnen("stand");
    m.beobachteMelden();
  } catch { /* ohne Leiste geht alles im Hauptfenster */ }
}

export const leisteSchliessen = () => fenster?.close();
const gross = () => window.focus();

function inhalt() {
  const a = z.aufnahme;
  if (a) return aufnahme(a);
  if (!z.ich) return [info("Gesperrt", "Zum Weiterarbeiten anmelden"), knopf("primaer", "Anmelden", gross)];
  if (z.schritt === "pruefen") return eintrag(z.eintrag);
  const t = m.naechster();
  if (z.fehler) return [info("Das hat nicht geklappt", z.fehler, true), knopf("", "Öffnen", gross)];
  if (!t) return [info("Kein weiterer Termin", z.raum?.name || ""), knopf("", "Öffnen", gross)];
  const geht = m.moeglich(t) === "aufnehmen";
  return [
    info(m.patientName(t), geht ? `${uhrzeit(t.beginn)} · Leertaste halten oder klicken` : `${uhrzeit(t.beginn)} · Bitte im großen Fenster ansehen`),
    geht
      ? knopf("primaer", "Aufnahme starten", () => m.aufnahmeStarten(t), { ico: "mikro", "data-haupt": true, disabled: z.beschaeftigt })
      : knopf("", "Öffnen", gross),
  ];
}

const info = (titel, text, fehler) => h("div.l-info", {}, h("strong", {}, titel), h(`span${fehler ? ".fehlertext" : ""}`, { title: text }, text));

function aufnahme(a) {
  if (a.phase === "beendet") {
    return [info(a.kontext.name, a.stoppHaengt ? "Übertragung hängt" : "Rest wird übertragen …"), a.stoppHaengt && knopf("", "Öffnen", gross)];
  }
  const p = a.phase === "pausiert";
  teile = { zeit: h("strong.zahl.l-zeit"), text: h("span"), balken: [h("i"), h("i")] };
  return [
    h("div.l-info", {}, h("div.l-kopf", {}, p ? badge("neutral", "Pausiert") : badge("aufnahme", "Aufnahme"), teile.zeit), teile.text),
    h("div.l-pegel", { "aria-hidden": "true" }, teile.balken.map((b) => h("div.spur", {}, b))),
    knopf("", p ? "Weiter" : "Pause", m.pause),
    knopf("rot", "Beenden", m.beenden, { ico: "stopp", "data-haupt": true }),
  ];
}

function eintrag(e) {
  const s = e?.stand?.status;
  if (z.fehler) return [info("Das hat nicht geklappt", z.fehler, true), knopf("", "Öffnen", gross)];
  if (!s || inArbeit(s)) return [info(e.name, "Eintrag wird erstellt …"), knopf("", "Tagesplan", m.zumPlan)];
  if (wartetAufEinfuegen(s)) {
    return [
      info(e.name, e.kopiert ? "Kopiert. In der Kartei mit Strg+V einfügen." : "Freigegeben, noch nicht eingefügt"),
      knopf(e.kopiert ? "" : "primaer", "Kopieren", () => m.kopieren(fenster), { ico: "kopie" }),
      knopf(e.kopiert ? "primaer" : "", "Eingefügt", m.eingefuegt, { disabled: !e.kopiert || z.beschaeftigt }),
    ];
  }
  if (uebergeben(s) || s === "abgebrochen") {
    return [info(e.name, s === "abgebrochen" ? "Abgebrochen" : "Eingefügt, Audio gelöscht"), knopf("primaer", "Nächster Termin", m.zumPlan)];
  }
  const n = m.offeneFragen().length;
  return [info(e.name, n ? `${n === 1 ? "1 Rückfrage" : `${n} Rückfragen`} offen` : "Bereit zur Freigabe"), knopf("primaer", "Prüfen", gross)];
}

export function leisteZeichnen(art) {
  if (!fenster) return;
  if (art !== "pegel") {
    teile = null;
    fenster.document.body.replaceChildren(...inhalt().filter(Boolean));
  }
  const a = z.aufnahme;
  if (!a || !teile) return;
  teile.zeit.textContent = dauer(a.sekunden);
  teile.text.textContent = a.kurzhinweis || a.kontext.name;
  teile.text.className = a.kurzhinweis ? "warnung" : "";
  [a.pegel.links, a.pegel.rechts].forEach((db, i) => { teile.balken[i].style.transform = `scaleX(${anteil(db)})`; });
}

export const anteil = (db) => Math.max(0, Math.min(1, (db + 60) / 60)).toFixed(3);
