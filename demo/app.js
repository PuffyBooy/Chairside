/* Chairside – klickbare Vorschau.
   Reines HTML/CSS/JS ohne Abhängigkeiten. Keine KI, kein Server, kein Mikrofon,
   keine Cookies, kein Speichern. Alle Namen, Nummern und Inhalte sind erfunden.
   Abläufe nach den SwiftUI-Apps in apps/ (Etappe 2): Raumgerät = iPad ODER iMac,
   beide nehmen auf, beantworten Rückfragen, bearbeiten Text und geben frei. */
"use strict";

/* ---------- Symbole (eigene, einfache Linien) ---------- */
const SYM = {
  haus: '<path d="M3.5 11 12 4l8.5 7v8.5a1 1 0 0 1-1 1H15v-6H9v6H4.5a1 1 0 0 1-1-1z"/>',
  kalender: '<rect x="3.5" y="5" width="17" height="15.5" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
  personen: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.6-3.6 3.3-5.5 6.5-5.5s5.9 1.9 6.5 5.5M16 4.8a3.3 3.3 0 0 1 0 6.4M18.5 14.8c1.7.7 2.8 2.4 3 5.2"/>',
  freigabe: '<path d="M6 3h8l4 4v13a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="m9 13.5 2 2 4-4"/>',
  eintraege: '<path d="M6 3h12a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="M9 8h6M9 12h6M9 16h4"/>',
  leistungen: '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h6"/>',
  lernen: '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5zM4 20.5A2.5 2.5 0 0 0 6.5 23H20"/>',
  mikro: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>',
  einstellungen: '<circle cx="12" cy="12" r="3"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/>',
  suche: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
  filter: '<path d="M4 5h16l-6 7.5V19l-4 1.5v-8z"/>',
  runter: '<path d="m6 9 6 6 6-6"/>',
  links: '<path d="m15 6-6 6 6 6"/>',
  rechts: '<path d="m9 6 6 6-6 6"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  export: '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
  mehr: '<path d="M6 12h.01M12 12h.01M18 12h.01" stroke-width="3"/>',
  abspielen: '<path d="M7 4.5v15l12-7.5z"/>',
  hinweis: '<circle cx="12" cy="12" r="9"/><path d="M12 7.5V13M12 16.5v.01"/>',
  finger: '<path d="M12 11v3.5c0 2.5-.8 4.5-2 6M8.5 8.8A4 4 0 0 1 16 11v2.5c0 2.6-.5 4.8-1.5 6.5M5.5 7.5A8 8 0 0 1 20 11v1.5M4 11.5v.5c0 2-.4 3.6-1 5M19.6 16c-.3 1.5-.7 2.8-1.3 4"/>',
  schloss: '<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/>',
  pause: '<path d="M9 5v14M15 5v14"/>',
  stopp: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
  person: '<circle cx="12" cy="8" r="4"/><path d="M4.5 20.5c.8-4 3.8-6 7.5-6s6.7 2 7.5 6"/>',
  schild: '<path d="M12 3l7.5 3v5.5c0 4.6-3.2 8.2-7.5 9.5-4.3-1.3-7.5-4.9-7.5-9.5V6z"/><path d="m9 12 2 2 4-4"/>',
  zahn: '<path d="M7.5 3.5c-2.8 0-4 2.3-4 4.8 0 3 1.4 4.3 1.9 7.2.4 2.6 1 5 2.4 5 1.6 0 1.6-5 4.2-5s2.6 5 4.2 5c1.4 0 2-2.4 2.4-5 .5-2.9 1.9-4.2 1.9-7.2 0-2.5-1.2-4.8-4-4.8-1.9 0-3 1.1-4.5 1.1S9.4 3.5 7.5 3.5z"/>',
  haken: '<path d="M5 12.5 9.5 17 19 7.5"/>',
  kopieren: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
  stift: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
};
const ico = (name, klasse = "ico") => `<svg class="${klasse}" viewBox="0 0 24 24" aria-hidden="true">${SYM[name]}</svg>`;
const esc = (s) => String(s).replace(/[&<>"]/g, (z) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[z]);

/* ---------- Erfundene Daten ---------- */
const DATUM = "Dienstag, 8. Dezember 2026";
const JETZT = 3 + 10 / 30; // 09:40 in Halbstunden ab 08:00
const PRAXEN = {
  a: { name: "Ordination Dr. Beispiel", ort: "Musterdorf, Tirol", logo: "B", farben: ["#4E7D5B", "#3F6A4B", "#EEF4EF", "#DAE7DD"], farbname: "Salbei" },
  b: { name: "Zahnzentrum Musterstraße", ort: "Wien", logo: "ZM", farben: ["#3B63A6", "#2F5088", "#EDF2FA", "#D6E1F2"], farbname: "Blau" },
};
const PERSONEN = [
  { id: "eb", name: "Dr. Eva Beispiel", rolle: "Zahnärztin", arzt: true },
  { id: "mm", name: "Dr. Max Muster", rolle: "Zahnarzt", arzt: true },
  { id: "sv", name: "Sarah Vorlage", rolle: "Assistenz", arzt: false },
  { id: "te", name: "Tom Exempel", rolle: "Assistenz", arzt: false },
  { id: "lm", name: "Lisa Modell", rolle: "Prophylaxe", arzt: false },
];
const person = (id) => PERSONEN.find((p) => p.id === id);
const initialen = (name) => name.replace("Dr. ", "").split(" ").map((w) => w[0]).join("");
const RAEUME = [
  { id: 1, name: "Raum 1", wer: "Dr. Eva Beispiel", geraet: "iPad" },
  { id: 2, name: "Raum 2", wer: "Dr. Max Muster", geraet: "iMac" },
  { id: 3, name: "Raum 3", wer: "Prophylaxe", geraet: "iPad" },
];
const SLOTS = ["08:00", "08:30", "09:00", "09:30", "10:00", "10:30", "11:00", "11:30", "12:00", "12:30"];
const bisZeit = (t) => { const m = 8 * 60 + (t.slot + t.dauer) * 30; return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`; };

const feld = (titel, wert, zitat) => ({ titel, wert, zitat: zitat || null, geaendert: false });

function anfangsZustand() {
  return {
    geraet: "ipad",
    praxis: "a",
    nachAufnahme: { eb: "gleich", mm: "spaeter" },
    termine: [
      { id: "t1", raum: 1, behandler: "eb", slot: 0, dauer: 1, name: "Josef Beispiel", was: "Kontrolle", status: "freigegeben" },
      { id: "t2", raum: 1, behandler: "eb", slot: 1, dauer: 1, name: "Maria Platzhalter", was: "Mundhygiene", status: "freigegeben" },
      { id: "t3", raum: 1, behandler: "eb", slot: 2, dauer: 1, name: "Lena Test", was: "Füllung", status: "eintrag" },
      { id: "t4", raum: 1, behandler: "eb", slot: 3, dauer: 1, name: "Anna Muster", was: "Kontrolle Füllung 36", status: "geplant", patient: true, letzter: { datum: "12.11.2026", wer: "Dr. Eva Beispiel", text: "Karies 36 MO, Kompositfüllung. Über Empfindlichkeit aufgeklärt, zugestimmt. Kontrolle in 4 Wochen." } },
      { id: "t5", raum: 1, behandler: "eb", slot: 4, dauer: 2, name: "Franz Exempel", was: "Wurzelbehandlung", status: "geplant" },
      { id: "t6", raum: 1, behandler: "eb", slot: 6, dauer: 1, name: "Ines Normal", was: "Beratung", status: "einwilligung" },
      { id: "t7", raum: 2, behandler: "mm", slot: 1, dauer: 2, name: "Ben Kopie", was: "Krone Präparation", status: "freigegeben" },
      { id: "t8", raum: 2, behandler: "mm", slot: 3, dauer: 2, name: "Paul Probe", was: "Extraktion 48", status: "geplant", letzter: { datum: "03.10.2026", wer: "Dr. Max Muster", text: "Kontrolle. Weisheitszahn 48 halb durchgebrochen, drückt zeitweise. Entfernung besprochen, Termin vereinbart." } },
      { id: "t9", raum: 2, behandler: "mm", slot: 5, dauer: 2, name: "Karl Entwurf", was: "Implantat Beratung", status: "geplant" },
      { id: "t10", raum: 3, behandler: "lm", slot: 0, dauer: 2, name: "Tina Beispiel", was: "Prophylaxe", status: "freigegeben" },
      { id: "t11", raum: 3, behandler: "lm", slot: 5, dauer: 2, name: "Hanna Modell", was: "Prophylaxe", status: "einwilligung" },
      { id: "t12", raum: 3, behandler: "lm", slot: 8, dauer: 1, name: "Georg Vorlage", was: "Prophylaxe", status: "geplant" },
    ],
    eintraege: [lenaEintrag(), ottoEintrag()],
    // Aufgaben für die Assistenz: entstehen erst bei der Freigabe aus dem Eintrag
    aufgaben: [
      { id: "a-1", art: "labor", text: "Abdruck ins Labor (Schiene)", frist: null, vorschlag: null, name: "Josef Beispiel", wer: "eb", datum: "08.12.2026", erledigt: false },
      { id: "a-2", art: "kostenvoranschlag", text: "Kostenvoranschlag Krone 46 schicken", frist: null, vorschlag: null, name: "Ben Kopie", wer: "mm", datum: "08.12.2026", erledigt: false },
      { id: "a-3", art: "termin", text: "Termin vereinbaren: Kontrolle", frist: "in einem halben Jahr", vorschlag: "08.06.2027", name: "Maria Platzhalter", wer: "eb", datum: "08.12.2026", erledigt: true, erledigtVon: "sv" },
    ],
    heuteFreigegeben: 5,
    raum: {
      ipad: raumGeraet(1),
      imac: raumGeraet(2),
    },
    mac: {
      zentrale: { user: "eb", ansicht: "kalender", eintrag: "e-lena", filter: "offen", aufgabenErledigt: false },
      imac: { ansicht: "raum", eintrag: null, filter: "offen" },
    },
    anderer: null, // offene Freitext-Antwort „Anderer Zahn“: { eintrag, rf }
  };
}
function raumGeraet(raum) {
  return { raum, user: null, person: null, pin: "", ansicht: "anmeldung", gewaehlt: null, sekunden: 0, pausiert: false, schritt: 0, pegel: 0 };
}

function lenaEintrag() {
  return {
    id: "e-lena", termin: "t3", behandler: "eb", name: "Lena Test", zeit: "09:00", raum: "Raum 1", dauer: "24 Min.",
    kopf: "08.12.2026, 09:00–09:24 · Raum 1 · Dr. Eva Beispiel", status: "offen",
    felder: [
      feld("Kurzfassung", "Füllung 16 O mit Randspalt, mit Komposit erneuert. Über Empfindlichkeit aufgeklärt. Melden bei Beschwerden.", "Des mach ma glei neu, mit Komposit."),
      feld("Anlass", "Kälteempfindlich oben rechts", "Bei was Kaltem ziagt's oben rechts recht."),
      feld("Anamnese", "Keine Änderungen", "Sonst is alles beim Alten."),
      feld("Befund 16 O", "Füllung mit Randspalt", "Beim Sechser oben is a Spalt bei der Füllung."),
      feld("Therapie 16 O", "Kompositfüllung", "Des mach ma glei neu, mit Komposit."),
      feld("Aufklärung", "Füllung 16 erneuern", "Des mach ma glei neu, mit Komposit."),
      feld("Aufklärung · Risiko", "Einige Tage empfindlich möglich", "Kann sein, dass es a paar Tag empfindlich is."),
      feld("Aufklärung · Frage", "„Darf i nachher glei was essen?“ – nach zwei Stunden", "Darf i nachher glei was essen? – In zwa Stund."),
      feld("Aufklärung · Entscheidung", "offen (Rückfrage)", null),
      feld("Folgetermin", "Bei Bedarf", "Wenn's no weh tuat, meldn S' Ihna."),
    ],
    aufgaben: [],
    leistungen: [{ pos: "POS-0003", text: "Füllung einflächig", zahn: "16", gestrichen: false }],
    rueckfragen: [{
      frage: "Hat die Patientin selbst so entschieden?",
      zitat: "„Passt des so für Sie?“ – Antwort im Gespräch unverständlich", zeit: "14:05",
      antworten: [
        { text: "Zugestimmt", feld: "Aufklärung · Entscheidung", setze: "Zugestimmt" },
        { text: "Abgelehnt", feld: "Aufklärung · Entscheidung", setze: "Abgelehnt" },
        { text: "Bedenkzeit erbeten", feld: "Aufklärung · Entscheidung", setze: "Bedenkzeit erbeten" },
        { text: "Nicht dokumentieren", entferne: "Aufklärung · Entscheidung" },
      ],
      antwort: null,
    }],
  };
}
function ottoEintrag() {
  return {
    id: "e-otto", termin: null, behandler: "eb", name: "Otto Vorbild", zeit: "gestern", raum: "Raum 1", dauer: "31 Min.",
    kopf: "07.12.2026, 15:00–15:31 · Raum 1 · Dr. Eva Beispiel", status: "offen",
    felder: [
      feld("Kurzfassung", "Halbjährliche Kontrolle ohne Auffälligkeiten. Nächste Kontrolle in 6 Monaten.", "Schaut alles guat aus."),
      feld("Anlass", "Halbjährliche Kontrolle", "I bin zur Kontrolle do."),
      feld("Befund", "Keine Auffälligkeiten erwähnt", "Schaut alles guat aus."),
      feld("Folgetermin", "Kontrolle in 6 Monaten", "In an halben Jahr sehn ma uns wieder."),
    ],
    aufgaben: [{ art: "termin", text: "Termin vereinbaren: Kontrolle", frist: "in einem halben Jahr", vorschlag: "07.06.2027", zitat: "In an halben Jahr sehn ma uns wieder." }],
    leistungen: [{ pos: "POS-0004", text: "Kontrolle", zahn: "", gestrichen: false }],
    rueckfragen: [],
  };
}
function annaEintrag() {
  return {
    id: "e-anna", termin: "t4", behandler: "eb", name: "Anna Muster", zeit: "09:30", raum: "Raum 1", dauer: "28 Min.",
    kopf: "08.12.2026, 09:30–09:58 · Raum 1 · Dr. Eva Beispiel", status: "offen",
    felder: [
      feld("Kurzfassung", "Füllung 36 MO undicht, mit Komposit erneuert (Leitungsanästhesie). Über Empfindlichkeit aufgeklärt, zugestimmt. Kontrolle in 2 Wochen.", "Die Füllung am Sechser is undicht."),
      feld("Anlass", "Schmerzen beim Kauen unten links seit etwa einer Woche", "Seit a Wochn tuat's unten links beim Beißen weh."),
      feld("Anamnese", "Keine neuen Medikamente", "Medikamente nimm i nach wie vor keine."),
      feld("Befund 36 MO", "Füllung undicht", "Die Füllung am Sechser is undicht."),
      feld("Therapie 36 MO", "Kompositfüllung, Leitungsanästhesie", "Mach ma neu, mit Komposit. A Spritzerl kriegen S' vorher."),
      feld("Aufklärung", "Füllung 36 erneuern", "Mach ma neu, mit Komposit."),
      feld("Aufklärung · Risiko", "Einige Tage empfindlich möglich", "Kann sein, dass er a paar Tag empfindlich is."),
      feld("Aufklärung · Entscheidung", "Zugestimmt", "Passt."),
      feld("Folgetermin", "Kontrolle in 2 Wochen", "Kommen S' in zwa Wochn nomal."),
    ],
    aufgaben: [{ art: "termin", text: "Termin vereinbaren: Kontrolle", frist: "in 2 Wochen", vorschlag: "22.12.2026", zitat: "Kommen S' in zwa Wochn nomal." }],
    leistungen: [
      { pos: "POS-0000", text: "Füllung zweiflächig", zahn: "36", gestrichen: false },
      { pos: "POS-0001", text: "Leitungsanästhesie", zahn: "36", gestrichen: false },
    ],
    rueckfragen: [{
      frage: "Welcher Zahn ist „der dahinter“ gemeint?",
      zitat: "„…und der dahinter schaut a nit guat aus.“", zeit: "03:12",
      antworten: [
        { text: "37", neuesFeld: ["Befund 37", "Auffällig laut Gespräch, nicht näher beschrieben", "…und der dahinter schaut a nit guat aus."] },
        { text: "38", neuesFeld: ["Befund 38", "Auffällig laut Gespräch, nicht näher beschrieben", "…und der dahinter schaut a nit guat aus."] },
        { text: "Anderer Zahn", anderer: true },
        { text: "Nicht dokumentieren" },
      ],
      antwort: null,
    }],
  };
}
function paulEintrag() {
  return {
    id: "e-paul", termin: "t8", behandler: "mm", name: "Paul Probe", zeit: "09:30", raum: "Raum 2", dauer: "41 Min.",
    kopf: "08.12.2026, 09:30–10:11 · Raum 2 · Dr. Max Muster", status: "offen",
    felder: [
      feld("Kurzfassung", "Weisheitszahn 48 teilweise durchgebrochen, entfernt (Leitungsanästhesie, Naht). Über Schwellung aufgeklärt, zugestimmt. Nahtentfernung vereinbart.", "Den nehm ma heut raus. Zwa Stich mach ma."),
      feld("Anlass", "Druck und Schmerzen hinten unten rechts", "Hinten unten rechts druckt's scho länger."),
      feld("Anamnese", "Nimmt keine Medikamente", "Medikamente nimm i keine."),
      feld("Befund 48", "Weisheitszahn nur teilweise durchgebrochen", "Der Weisheitszahn is nur halb durch."),
      feld("Therapie 48", "Entfernung, Leitungsanästhesie, Naht", "Den nehm ma heut raus. Zwa Stich mach ma."),
      feld("Aufklärung", "Entfernung 48", "Den nehm ma heut raus."),
      feld("Aufklärung · Risiko", "Schwellung und Schmerzen einige Tage möglich", "Des kann a paar Tag dick werden."),
      feld("Aufklärung · Alternative", "Beobachten und später entscheiden", "Ma kann a no zuwarten, aber er wird wieder drucken."),
      feld("Aufklärung · Frage", "„Kann i morgen arbeiten?“ – ja, ohne schwere körperliche Arbeit", "Kann i morgen arbeiten? – Ja, nur nix Schweres heben."),
      feld("Aufklärung · Entscheidung", "Zugestimmt", "Is recht, machen ma's."),
      feld("Folgetermin", "Nahtentfernung", "Die Fäden ziehn ma dann in a Wochn oder so."),
    ],
    aufgaben: [
      { art: "termin", text: "Termin vereinbaren: Nahtentfernung", frist: "in a Wochn oder so", vorschlag: null, zitat: "Die Fäden ziehn ma dann in a Wochn oder so." },
      { art: "rezept", text: "Rezept Schmerzmittel (Platzhalter C) mitgeben", frist: null, vorschlag: null, zitat: "Sarah, gib eam bitte as Rezept für Platzhalter C mit." },
    ],
    leistungen: [
      { pos: "POS-0005", text: "Entfernung", zahn: "48", gestrichen: false },
      { pos: "POS-0001", text: "Leitungsanästhesie", zahn: "48", gestrichen: false },
      { pos: "POS-0006", text: "Naht", zahn: "48", gestrichen: false },
    ],
    rueckfragen: [{
      frage: "Wann ist die Nahtentfernung?",
      zitat: "„Die Fäden ziehn ma dann in a Wochn oder so.“", zeit: "38:40",
      antworten: [
        { text: "In 7 Tagen", feld: "Folgetermin", setze: "Nahtentfernung in 7 Tagen", aufgabe: ["in 7 Tagen", "15.12.2026"] },
        { text: "In 10 Tagen", feld: "Folgetermin", setze: "Nahtentfernung in 10 Tagen", aufgabe: ["in 10 Tagen", "18.12.2026"] },
        { text: "Nicht dokumentieren" },
      ],
      antwort: null,
    }],
  };
}
const VORLAGEN = { t4: annaEintrag, t8: paulEintrag };

let Z = anfangsZustand();
const uhren = { ipad: {}, imac: {} };

/* ---------- Ableitungen ---------- */
const termin = (id) => Z.termine.find((t) => t.id === id);
const eintrag = (id) => Z.eintraege.find((e) => e.id === id);
const eintragZuTermin = (tid) => Z.eintraege.find((e) => e.termin === tid);
const offeneRf = (e) => (e ? e.rueckfragen.filter((r) => !r.antwort) : []);
const rueckfrageOffen = (e) => !!e && e.status === "offen" && offeneRf(e).length > 0;

function status(t) {
  if (t.status === "eintrag") {
    const e = eintragZuTermin(t.id);
    if (!e) return "geplant";
    if (e.status !== "offen") return "freigegeben";
    return rueckfrageOffen(e) ? "rueckfrage" : "freigabe";
  }
  return t.status;
}
const STATUS = {
  freigegeben: ["ok", "Freigegeben"],
  rueckfrage: ["offen", "Rückfrage"],
  freigabe: ["offen", "Wartet auf Freigabe"],
  aufnahme: ["aufnahme", "Aufnahme"],
  verarbeitung: ["neutral", "Wird erstellt"],
  geplant: ["neutral", "Geplant"],
  einwilligung: ["offen", "Einwilligung fehlt"],
};
const badge = (art, text) => `<span class="badge ${art}">${esc(text)}</span>`;
const statusBadge = (t, ipad = false) => {
  const s = status(t);
  let [art, text] = STATUS[s];
  if (ipad && s === "freigabe") text = "In Freigabe";
  return badge(art, text);
};
const offeneEintraege = () => Z.eintraege.filter((e) => e.status === "offen");
const praxis = () => PRAXEN[Z.praxis];
const zeit = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
const R = () => Z.raum[Z.geraet];
const M = () => Z.mac[Z.geraet];
const ich = () => (Z.geraet === "zentrale" ? Z.mac.zentrale.user : Z.raum[Z.geraet].user);
const istBehandler = (e) => ich() === e.behandler;
const istArzt = () => { const p = person(ich()); return !!(p && p.arzt); };

// Tagesplan eines Raums wie in der App: Jetzt, Später, Erledigt
function tagesplan(raum) {
  const alle = Z.termine.filter((t) => t.raum === raum);
  const erledigt = alle.filter((t) => ["freigegeben", "rueckfrage", "freigabe"].includes(status(t)));
  const rest = alle.filter((t) => !erledigt.includes(t));
  const jetzt = rest.filter((t) => ["aufnahme", "verarbeitung"].includes(status(t)) || (t.slot <= JETZT && t.slot + t.dauer > JETZT));
  const naechster = rest.find((t) => !jetzt.includes(t));
  if (!jetzt.length && naechster) jetzt.push(naechster);
  const spaeter = rest.filter((t) => !jetzt.includes(t));
  return { jetzt, spaeter, erledigt };
}

function karteiText(e) {
  const zeilen = e.felder.map((f) => `${f.titel}: ${f.wert}`);
  const l = e.leistungen.filter((x) => !x.gestrichen).map((x) => `${x.pos} ${x.text}${x.zahn ? " (" + x.zahn + ")" : ""}`);
  zeilen.splice(zeilen.length - 1, 0, `Leistungen: ${l.length ? l.join(", ") : "keine"}`);
  return zeilen.join("\n");
}

/* ---------- Gemeinsame Eintrags-Bausteine ---------- */
function rueckfrageBloecke(e, gross = false) {
  let html = "";
  e.rueckfragen.forEach((r, i) => {
    if (r.antwort) return;
    const darf = istBehandler(e) && e.status === "offen";
    const anderer = Z.anderer && Z.anderer.eintrag === e.id && Z.anderer.rf === i;
    html += `<div class="rueckfrage ${gross ? "gross" : ""}" role="group" aria-label="Rückfrage">
      <div class="rueckfrage-frage">${ico("hinweis")}Rückfrage: ${esc(r.frage)}</div>
      ${istArzt() ? `<div class="rueckfrage-zitat">${esc(r.zitat)} · bei ${r.zeit}</div>` : ""}
      ${darf ? `<div class="rueckfrage-antworten">${r.antworten.map((a, j) => `<button data-aktion="antwort" data-id="${e.id}" data-wert="${i}:${j}">${esc(a.text)}</button>`).join("")}</div>
        ${anderer ? `<form class="anderer" data-form="anderer" data-id="${e.id}" data-wert="${i}"><label>Zahn (FDI) <input name="zahn" inputmode="numeric" maxlength="2" autocomplete="off" required></label><button class="knopf primaer" type="submit">Übernehmen</button></form>` : ""}`
        : `<p class="rueckfrage-nur">Nur ${esc(person(e.behandler).name)} kann antworten.</p>`}
    </div>`;
  });
  const beantwortet = e.rueckfragen.filter((r) => r.antwort);
  if (beantwortet.length) {
    html += beantwortet.map((r) => `<div class="beantwortet">${ico("haken")}<span>${esc(r.frage)} <b>${esc(r.antwort)}</b></span></div>`).join("");
  }
  return html;
}

function leistungsZeilen(e) {
  const darf = istBehandler(e) && e.status === "offen";
  if (!e.leistungen.length) return `<span class="gedaempft">Keine</span>`;
  return e.leistungen.map((l, i) => `<div class="leistung-zeile ${l.gestrichen ? "gestrichen" : ""}">
      <span>${l.pos} ${esc(l.text)}${l.zahn ? ", " + l.zahn : ""}</span>${badge("neutral", "nach Regel")}
      ${darf ? `<button class="link-knopf" data-aktion="streichen" data-id="${e.id}" data-wert="${i}">${l.gestrichen ? "Wieder aufnehmen" : "Streichen"}</button>` : ""}
    </div>`).join("");
}

/* ---------- Mac „Klar“: Zentrale und iMac im Raum ---------- */
const NAV = [
  ["Praxisalltag", [["uebersicht", "Übersicht", "haus"], ["kalender", "Kalender", "kalender"], ["patienten", "Patient:innen", "personen"], ["freigaben", "Freigaben", "freigabe"], ["aufgaben", "Aufgaben", "haken"]]],
  ["Dokumentation", [["eintraege", "Einträge", "eintraege"], ["leistungen", "Leistungen", "leistungen"], ["lernen", "Lernen", "lernen"]]],
  ["System", [["raeume", "Räume & Mikros", "mikro"], ["einstellungen", "Einstellungen", "einstellungen"]]],
];

function macSeitenleiste() {
  const p = praxis();
  const aktiv = M().ansicht === "akte" ? "patienten" : M().ansicht;
  const navKnopf = (id, text, sym, zaehler = "") => `<button class="nav-eintrag ${aktiv === id ? "aktiv" : ""}" data-aktion="mac" data-wert="${id}" ${aktiv === id ? 'aria-current="page"' : ""}>${ico(sym)}${text}${zaehler}</button>`;
  let html = `<nav class="seitenleiste" aria-label="Navigation">
    <div class="ampel" aria-hidden="true"><i></i><i></i><i></i></div>
    <button class="praxis-wahl" data-aktion="mac" data-wert="einstellungen" title="Praxis-Darstellung">
      <span class="praxis-logo">${esc(p.logo)}</span>
      <span class="praxis-text"><b>${esc(p.name)}</b><span>${esc(p.ort)}</span></span>
      ${ico("runter")}
    </button>`;
  if (Z.geraet === "imac") {
    const r = Z.raum.imac;
    html += `<div class="nav-gruppe">Behandlungsraum</div>${navKnopf("raum", "Raum 2", "mikro", r.ansicht === "aufnahme" ? '<span class="punkt-rot" aria-label="Aufnahme läuft"></span>' : "")}`;
  }
  for (const [gruppe, eintraege] of NAV) {
    html += `<div class="nav-gruppe">${gruppe}</div>`;
    for (const [id, text, sym] of eintraege) {
      const n = id === "freigaben" ? offeneEintraege().length : id === "aufgaben" ? Z.aufgaben.filter((a) => !a.erledigt).length : 0;
      html += navKnopf(id, text, sym, n ? `<span class="zaehler">${n}</span>` : "");
    }
  }
  const u = person(ich());
  html += `<button class="person-unten" data-aktion="personMenue" title="Abmelden oder Person wechseln"><span class="avatar">${initialen(u.name)}</span><span><b>${esc(u.name)}</b><span>${esc(u.rolle)}</span></span></button></nav>`;
  return html;
}

function brotkrumen(teile, rechts = "") {
  const krumen = teile
    .map((t, i) => (i === teile.length - 1 ? `<span class="hier">${esc(t[0])}</span>` : t[1] ? `<button data-aktion="mac" data-wert="${t[1]}">${esc(t[0])}</button>` : `<span>${esc(t[0])}</span>`))
    .join("<span>/</span>");
  return `<div class="kopf"><div class="brotkrumen"><button data-aktion="mac" data-wert="${Z.geraet === "imac" ? "raum" : "uebersicht"}" aria-label="Start">${ico("haus")}</button><span>/</span>${krumen}</div>${rechts}</div>`;
}
const titel = (sym, h1, unter) => `<div class="titel"><div class="titel-kachel">${ico(sym)}</div><div><h1>${h1}</h1><p>${unter}</p></div></div>`;

function kennzahlen() {
  const heute = Z.termine;
  const erledigt = heute.filter((t) => status(t) === "freigegeben").length;
  const laufend = heute.filter((t) => status(t) === "aufnahme");
  const offen = offeneEintraege();
  const mitRf = offen.filter(rueckfrageOffen).length;
  const einw = heute.filter((t) => status(t) === "einwilligung").sort((a, b) => a.slot - b.slot);
  return `<div class="kennzahlen">
    <div class="kennzahl"><span>Termine heute</span><b class="zahl">${heute.length}</b><small>davon ${erledigt} erledigt</small></div>
    <div class="kennzahl"><span>Aufnahmen laufen</span><b class="zahl">${laufend.length}</b><small>${laufend.map((t) => "Raum " + t.raum).join(", ") || "keine"}</small></div>
    <button class="kennzahl" data-aktion="mac" data-wert="freigaben"><span>Warten auf Freigabe</span><b class="zahl">${offen.length}</b><small>${mitRf} mit Rückfrage</small></button>
    <div class="kennzahl"><span>Einwilligung fehlt</span><b class="zahl">${einw.length}</b><small>${einw.length ? "nächste um " + SLOTS[einw[0].slot] : "keine"}</small></div>
  </div>`;
}

function macKalender() {
  let html = brotkrumen(
    [["Kalender"]],
    `<span class="kopf-info">Aus der Ordinationssoftware · 09:40</span>
     <button class="knopf nur-ico" data-aktion="nicht" aria-label="Vorheriger Tag">${ico("links")}</button>
     <button class="knopf" data-aktion="nicht">Heute</button>
     <button class="knopf nur-ico" data-aktion="nicht" aria-label="Nächster Tag">${ico("rechts")}</button>
     <button class="knopf primaer" data-aktion="nicht">${ico("plus")}Einwilligung erfassen</button>`
  );
  html += titel("kalender", "Kalender", `${DATUM} · 3 Räume`);
  html += kennzahlen();
  html += `<div class="werkzeuge"><button class="chip aktiv">Tag</button><button class="chip" data-aktion="nicht">Woche</button><button class="chip" data-aktion="nicht">Alle Räume ${ico("runter")}</button>
    <div class="rechts"><div class="suche">${ico("suche")}Patient:in suchen …</div><button class="knopf nur-ico" data-aktion="nicht" aria-label="Filter">${ico("filter")}</button></div></div>`;
  html += `<div class="kalender"><div class="kal-kopf"><span></span>${RAEUME.map((r) => `<span><b>${r.name}</b> · ${r.wer} <small class="geraet-marke">${r.geraet}</small></span>`).join("")}</div><div class="kal-raster">`;
  SLOTS.forEach((s, i) => {
    html += `<div class="kal-zeit zahl" style="grid-row:${i + 1};grid-column:1">${s}</div>`;
    for (let r = 0; r < 3; r++) html += `<div class="kal-zelle" style="grid-row:${i + 1};grid-column:${r + 2}"></div>`;
  });
  for (const t of Z.termine) {
    const s = status(t);
    html += `<button class="termin ${s === "aufnahme" ? "laeuft" : ""}" style="grid-row:${t.slot + 1} / span ${t.dauer};grid-column:${t.raum + 1}" data-aktion="termin" data-id="${t.id}">
      <span class="termin-zeile"><b>${esc(t.name)}</b>${statusBadge(t)}</span>${t.dauer > 1 ? `<small>${esc(t.was)}</small>` : ""}</button>`;
  }
  html += `<div class="jetzt-linie" style="top:${JETZT * 42}px" aria-hidden="true"></div></div></div>`;
  return html;
}

function feldZeilenMac(e) {
  const darf = istBehandler(e) && e.status === "offen";
  return e.felder
    .map((f, i) => `<div class="feld ${f.titel === "Kurzfassung" ? "kurz" : ""}"><span>${esc(f.titel)}</span><span>${esc(f.wert)}${f.geaendert ? " " + badge("info", "geändert") : ""}${f.zitat && istArzt() ? `<span class="zitat">„${esc(f.zitat)}“</span>` : ""}</span>
      ${darf ? `<button class="link-knopf" data-aktion="bearbeiten" data-id="${e.id}" data-wert="${i}" aria-label="${esc(f.titel)} bearbeiten" title="Bearbeiten">${ico("stift")}</button>` : "<span></span>"}</div>`)
    .join("") + `<div class="feld"><span>Leistungen</span><span>${leistungsZeilen(e)}</span><span></span></div>
      <div class="feld"><span>Aufgaben</span><span>${aufgabenZeilen(e)}<small class="gedaempft feld-hinweis">Gehen erst mit der Freigabe an die Assistenz.</small></span><span></span></div>`;
}

const ART = {
  termin: ["Termin vereinbaren", "kalender"],
  kostenvoranschlag: ["Kostenvoranschlag", "leistungen"],
  labor: ["Labor", "zahn"],
  rezept: ["Rezept", "eintraege"],
  ueberweisung: ["Überweisung", "export"],
  rueckruf: ["Rückruf", "person"],
  sonstiges: ["Sonstiges", "mehr"],
};
const fristText = (a) => (a.vorschlag ? `Vorschlag ${a.vorschlag}` : a.frist ? "Datum offen (Rückfrage)" : "");

// Aufgaben eines Eintrags: entstehen erst mit der Freigabe, Zitat nur für Ärzt:innen
function aufgabenZeilen(e, ipad = false) {
  if (!e.aufgaben.length) return ipad ? `<div class="z"><div class="z-text gedaempft">Keine</div></div>` : `<span class="gedaempft">Keine</span>`;
  return e.aufgaben.map((a) => {
    const unter = [a.frist ? `„${a.frist}“` : "", fristText(a)].filter(Boolean).join(" · ");
    const art = ART[a.art][0];
    const inhalt = `${a.text.startsWith(art) ? "" : `<b>${esc(art)}:</b> `}${esc(a.text)}${unter ? `<small class="gedaempft"> · ${esc(unter)}</small>` : ""}${a.zitat && istArzt() ? `<span class="zitat">„${esc(a.zitat)}“</span>` : ""}`;
    return ipad ? `<div class="z"><div class="z-text">${inhalt}</div></div>` : `<div class="aufgabe-zeile">${inhalt}</div>`;
  }).join("");
}

function eintragPanelMac(e) {
  const gesperrt = rueckfrageOffen(e);
  const behandler = person(e.behandler).name;
  let fuss;
  if (e.status === "uebergeben") {
    fuss = `<p>Übergeben. Das Audio ist gelöscht.</p>`;
  } else if (e.status === "freigegeben") {
    fuss = `<div class="kartei"><div class="kartei-kopf"><b>Kartei-Text</b><span>Freigegeben. In die Ordinationssoftware einfügen, dann bestätigen.</span></div>
      <pre>${esc(karteiText(e))}</pre>
      <div class="kartei-knoepfe"><button class="knopf" data-aktion="kopieren" data-id="${e.id}">${ico("kopieren")}Kartei-Text kopieren</button><button class="knopf primaer" data-aktion="eingefuegt" data-id="${e.id}">${ico("haken")}Eingefügt</button></div></div>`;
  } else if (!istBehandler(e)) {
    fuss = `<p>Nur ${esc(behandler)} kann freigeben.</p><button class="knopf primaer" disabled>${ico("finger")}Freigeben</button>`;
  } else {
    fuss = `<p>${gesperrt ? (offeneRf(e).length === 1 ? "Freigabe möglich, sobald die Rückfrage beantwortet ist." : "Freigabe möglich, sobald alle Rückfragen beantwortet sind.") : "Alles beantwortet. Mit der Freigabe unterschreibst du diesen Stand."}</p>
      <button class="knopf primaer" data-aktion="freigeben" data-id="${e.id}" ${gesperrt ? "disabled" : ""}>${ico("finger")}Freigeben</button>`;
  }
  return `<section class="eintrag-panel" aria-label="Eintrag">
    <div class="eintrag-kopf"><div><h2>${esc(e.name)}</h2><p>${esc(e.kopf)}</p></div>${istArzt() ? `<button class="knopf" data-aktion="anhoeren">${ico("abspielen")}Stelle nachhören</button>` : ""}</div>
    <div class="eintrag-koerper">${rueckfrageBloecke(e)}<div style="margin-top:10px">${feldZeilenMac(e)}</div></div>
    <div class="eintrag-fuss ${e.status === "freigegeben" ? "spalte" : ""}">${fuss}</div></section>`;
}

function macFreigaben() {
  const offen = offeneEintraege();
  const m = M();
  let liste;
  if (m.filter === "rueckfrage") liste = offen.filter(rueckfrageOffen);
  else if (m.filter === "freigegeben") liste = Z.eintraege.filter((e) => e.status !== "offen");
  else liste = offen;
  if (!liste.find((e) => e.id === m.eintrag)) m.eintrag = liste[0] ? liste[0].id : null;
  const e = m.eintrag ? eintrag(m.eintrag) : null;

  let html = brotkrumen(e ? [["Freigaben", "freigaben"], [e.name]] : [["Freigaben"]], `<div class="suche">${ico("suche")}Suchen …</div><button class="knopf nur-ico" data-aktion="nicht" aria-label="Filter">${ico("filter")}</button>`);
  html += titel("freigabe", "Freigaben", "Nur die behandelnde Ärztin oder der behandelnde Arzt gibt frei. Danach geht der Eintrag in die Ordinationssoftware.");
  const chip = (id, text, n) => `<button class="chip ${m.filter === id ? "aktiv" : ""}" data-aktion="filter" data-wert="${id}">${text} <span class="n zahl">${n}</span></button>`;
  html += `<div class="werkzeuge">${chip("offen", "Offen", offen.length)}${chip("rueckfrage", "Mit Rückfrage", offen.filter(rueckfrageOffen).length)}${chip("freigegeben", "Heute freigegeben", Z.heuteFreigegeben + Z.eintraege.filter((x) => x.status !== "offen").length)}</div>`;
  html += `<div class="freigabe-raster"><div class="liste-karten">`;
  if (!liste.length) html += `<div class="leer">${m.filter === "freigegeben" ? "In der Vorschau wurde heute noch nichts freigegeben." : "Nichts offen. Alles freigegeben."}</div>`;
  for (const x of liste) {
    const b = x.status === "uebergeben" ? badge("ok", "Übergeben") : x.status === "freigegeben" ? badge("ok", "Freigegeben") : rueckfrageOffen(x) ? badge("offen", `${offeneRf(x).length} Rückfrage`) : badge("neutral", "Bereit");
    html += `<button class="liste-karte ${x.id === m.eintrag ? "aktiv" : ""}" data-aktion="eintrag" data-id="${x.id}"><b>${esc(x.name)}</b><span class="zeit zahl">${x.zeit}</span><small>${x.raum} · ${esc(person(x.behandler).name)}</small>${b}</button>`;
  }
  html += `</div>${e ? eintragPanelMac(e) : `<div class="leer" style="align-self:start">Kein Eintrag ausgewählt.</div>`}</div>`;
  return html;
}

function macPatienten() {
  let html = brotkrumen([["Patient:innen"]], `<div class="suche">${ico("suche")}Name oder Nummer …</div><button class="knopf primaer" data-aktion="nicht">${ico("plus")}Neue Patient:in</button>`);
  html += titel("personen", "Patient:innen", "Stammdaten kommen aus der Ordinationssoftware. Chairside führt Einwilligungen und Einträge.");
  const zeilen = [
    ["Anna Muster", "Privat", "heute, 09:30", "ok", "Erteilt", true],
    ["Lena Test", "Privat", "heute, 09:00", "ok", "Erteilt"],
    ["Paul Probe", "Privat", "heute, 09:30", "ok", "Erteilt"],
    ["Ines Normal", "Kasse", "heute, 11:00", "offen", "Fehlt"],
    ["Hanna Modell", "Privat", "heute, 10:30", "offen", "Fehlt"],
    ["Otto Vorbild", "Privat", "gestern", "ok", "Erteilt"],
  ];
  html += `<table class="tabelle"><thead><tr><th>Name</th><th>Geboren</th><th>Versicherung</th><th>Termin</th><th>Einwilligung Aufnahme</th></tr></thead><tbody>`;
  for (const [n, v, t, art, text, akte] of zeilen) {
    html += `<tr class="klickbar" data-aktion="${akte ? "akte" : "nurAnna"}" tabindex="0"><td><b>${n}</b></td><td class="zahl">00.00.0000</td><td>${v}</td><td>${t}</td><td>${badge(art, text)}</td></tr>`;
  }
  html += `</tbody></table>`;
  return html;
}

function macAkte() {
  const t4 = termin("t4");
  const e = eintragZuTermin("t4");
  const rf = rueckfrageOffen(e);
  let html = brotkrumen([["Patient:innen", "patienten"], ["Anna Muster"]], `<button class="knopf" data-aktion="nicht">${ico("export")}Akte exportieren</button><button class="knopf nur-ico" data-aktion="nicht" aria-label="Mehr">${ico("mehr")}</button>`);
  html += `<div class="titel"><div class="titel-kachel avatar-gross">AM</div><div><h1>Anna Muster ${badge("neutral", "Privat")}</h1><p>geb. 00.00.0000 · Patientin seit 2021 · betreut von Dr. Eva Beispiel</p></div></div>`;
  html += `<div class="akte-raster">
    <div class="kachel"><div class="kachel-titel">${ico("person")}Stammdaten</div><div class="zeilen">
      <div class="z"><span>Telefon</span><span class="zahl">+43 000 000 000</span></div>
      <div class="z"><span>E-Mail</span><span>anna.muster@example.com</span></div>
      <div class="z"><span>Versicherung</span><span>Privat</span></div>
      <div class="z"><span>Ärztin</span><span>Dr. Eva Beispiel</span></div></div></div>
    <div class="kachel"><div class="kachel-titel">${ico("schild")}Einwilligung & Hinweise</div><div class="zeilen">
      <div class="z"><span>Aufnahme</span><span>${badge("ok", "Erteilt 12.03.2026")}</span></div>
      <div class="z"><span>Weitergabe</span><span>${badge("ok", "Erteilt")}</span></div>
      <div class="z"><span>Allergien</span><span>keine bekannt</span></div>
      <div class="z"><span>Hinweis</span><span>Platzhalter-Notiz</span></div></div></div>
    <div class="kachel"><div class="kachel-titel">${ico("kalender")}Termine<button class="link" data-aktion="mac" data-wert="kalender">Kalender</button></div><div class="termin-liste">
      <div class="t"><div><b>Heute, 09:30</b><small>Kontrolle Füllung 36 · Raum 1</small></div>${statusBadge(t4)}</div>
      <div class="t"><div><b class="zahl">22.12.2026, 10:00</b><small>Kontrolle · Raum 1</small></div>${badge("neutral", "Geplant")}</div>
      <div class="t"><div><b class="zahl">12.11.2026, 08:30</b><small>Füllung 36 · Raum 1</small></div>${badge("ok", "Freigegeben")}</div></div></div>
    <div class="kachel breit2"><div class="kachel-titel">${ico("zahn")}Zahnschema (FDI)<span class="legende">${badge("ok", "Füllung")}${badge("info", "Krone")}${badge("offen", "Rückfrage")}</span></div>${zahnschema(rf)}</div>
    <div class="kachel"><div class="kachel-titel">${ico("leistungen")}Leistungen 2026</div>
      <div class="leistung"><span>POS-0000 Füllung zweiflächig</span><span class="zahl">36</span></div>
      <div class="leistung"><span>POS-0001 Leitungsanästhesie</span><span class="zahl">36</span></div>
      <div class="leistung"><span>POS-0002 Krone</span><span class="zahl">46</span></div></div>
    <div class="kachel breit3"><div class="kachel-titel">${ico("eintraege")}Einträge</div>
      <table class="tabelle"><thead><tr><th>Datum</th><th>Anlass</th><th>Befund</th><th>Ärztin</th><th>Status</th></tr></thead><tbody>`;
  if (e) {
    const b = e.status !== "offen" ? badge("ok", "Freigegeben") : rf ? badge("offen", "1 Rückfrage") : badge("offen", "Wartet auf Freigabe");
    const befund = e.felder.filter((f) => f.titel.startsWith("Befund")).map((f) => `${f.titel.replace("Befund ", "")} ${f.wert}`).join("; ");
    html += `<tr class="klickbar" data-aktion="eintrag" data-id="${e.id}" tabindex="0"><td class="zahl">08.12.2026</td><td>Kontrolle Füllung 36</td><td>${esc(befund)}</td><td>Dr. Eva Beispiel</td><td>${b}</td></tr>`;
  } else if (["aufnahme", "verarbeitung"].includes(status(t4))) {
    html += `<tr><td class="zahl">08.12.2026</td><td>Kontrolle Füllung 36</td><td>–</td><td>Dr. Eva Beispiel</td><td>${statusBadge(t4)}</td></tr>`;
  }
  html += `<tr><td class="zahl">12.11.2026</td><td>Schmerzen unten links</td><td>36 MO Karies</td><td>Dr. Eva Beispiel</td><td>${badge("ok", "Freigegeben")}</td></tr>
      </tbody></table></div></div>`;
  return html;
}

function zahnschema(rueckfrage) {
  const oben = [18, 17, 16, 15, 14, 13, 12, 11, 21, 22, 23, 24, 25, 26, 27, 28];
  const unten = [48, 47, 46, 45, 44, 43, 42, 41, 31, 32, 33, 34, 35, 36, 37, 38];
  const art = (z) => {
    if (z === 18 || z === 28) return "fehlt";
    if (z === 36) return "f";
    if (z === 46) return "k";
    if (rueckfrage && (z === 37 || z === 38)) return "r";
    return "";
  };
  return `<div class="zahnschema">${[...oben, ...unten].map((z) => `<span class="zahn zahl ${art(z)}">${z}</span>`).join("")}</div>`;
}

function macUebersicht() {
  let html = brotkrumen([["Übersicht"]]);
  html += titel("haus", "Übersicht", `${DATUM} · angemeldet: ${esc(person(ich()).name)}`);
  html += kennzahlen();
  html += `<div class="kachel"><div class="kachel-titel">${ico("hinweis")}Braucht eine Handlung</div><table class="tabelle"><thead><tr><th>Was</th><th>Wer</th><th>Wo</th><th>Status</th></tr></thead><tbody>`;
  for (const e of offeneEintraege()) {
    html += `<tr class="klickbar" data-aktion="eintrag" data-id="${e.id}" tabindex="0"><td>Eintrag freigeben (${esc(person(e.behandler).name)})</td><td><b>${esc(e.name)}</b></td><td>${e.raum}</td><td>${rueckfrageOffen(e) ? badge("offen", "Rückfrage") : badge("neutral", "Bereit")}</td></tr>`;
  }
  for (const e of Z.eintraege.filter((x) => x.status === "freigegeben")) {
    html += `<tr class="klickbar" data-aktion="eintrag" data-id="${e.id}" tabindex="0"><td>Kartei-Text einfügen</td><td><b>${esc(e.name)}</b></td><td>${e.raum}</td><td>${badge("ok", "Freigegeben")}</td></tr>`;
  }
  for (const t of Z.termine.filter((x) => status(x) === "einwilligung")) {
    html += `<tr class="klickbar" data-aktion="nicht" tabindex="0"><td>Einwilligung erfassen</td><td><b>${esc(t.name)}</b></td><td>Raum ${t.raum}, ${SLOTS[t.slot]}</td><td>${badge("offen", "Einwilligung fehlt")}</td></tr>`;
  }
  html += `</tbody></table></div>`;
  return html;
}

function macAufgaben() {
  const m = M();
  const erledigt = !!m.aufgabenErledigt;
  const liste = Z.aufgaben.filter((a) => a.erledigt === erledigt);
  let html = brotkrumen([["Aufgaben"]]);
  html += titel("haken", "Aufgaben", "Was im Gespräch für die Assistenz angefallen ist. Entsteht erst mit der Freigabe durch die Ärztin oder den Arzt.");
  const chip = (wert, text, n) => `<button class="chip ${erledigt === wert ? "aktiv" : ""}" data-aktion="aufgabenFilter" data-wert="${wert ? "1" : ""}">${text} <span class="n zahl">${n}</span></button>`;
  html += `<div class="werkzeuge">${chip(false, "Offen", Z.aufgaben.filter((a) => !a.erledigt).length)}${chip(true, "Erledigt", Z.aufgaben.filter((a) => a.erledigt).length)}</div>`;
  if (!liste.length) return html + `<div class="platzhalter-seite"><h2>${erledigt ? "Noch nichts erledigt" : "Alles erledigt"}</h2><p>${erledigt ? "Abgehakte Aufgaben erscheinen hier." : "Neue Aufgaben kommen mit jeder Freigabe dazu."}</p></div>`;
  for (const [art, [name, sym]] of Object.entries(ART)) {
    const gruppe = liste.filter((a) => a.art === art).sort((a, b) => (a.vorschlag ? 0 : 1) - (b.vorschlag ? 0 : 1));
    if (!gruppe.length) continue;
    html += `<div class="kachel aufgaben-gruppe"><div class="kachel-titel">${ico(sym)}${esc(name)}<span class="n zahl">${gruppe.length}</span></div>`;
    for (const a of gruppe) {
      const unter = [`${a.name}`, `${person(a.wer).name}, ${a.datum}`, a.frist ? `„${a.frist}“` : "", a.erledigt && a.erledigtVon ? `erledigt von ${person(a.erledigtVon).name}` : ""].filter(Boolean).join(" · ");
      html += `<div class="aufgabe ${a.erledigt ? "erledigt" : ""}">
        <button class="abhaken" data-aktion="aufgabe" data-id="${a.id}" role="checkbox" aria-checked="${a.erledigt}" aria-label="${esc(a.text)} ${a.erledigt ? "wieder öffnen" : "erledigt"}">${a.erledigt ? ico("haken") : ""}</button>
        <div><b>${esc(a.text)}</b>${a.neu && !a.erledigt ? " " + badge("info", "neu") : ""}<small>${esc(unter)}</small></div>
        ${a.art === "termin" ? (a.vorschlag ? badge("neutral", "Vorschlag " + a.vorschlag) : badge("offen", "Datum offen")) : "<span></span>"}
      </div>`;
    }
    html += `</div>`;
  }
  html += `<p class="gedaempft">Ohne Zitat und ohne Transkript: Die Assistenz sieht nur die Aufgabe. Ein Terminvorschlag ist nur ein Vorschlag, gebucht wird in der Ordinationssoftware.</p>`;
  return html;
}

const PLATZHALTER = {
  eintraege: ["eintraege", "Einträge", "Alle freigegebenen Einträge, durchsuchbar und exportierbar."],
  leistungen: ["leistungen", "Leistungen", "Vorgeschlagene Leistungen nach festen Regeln, zur Übergabe an die Ordinationssoftware. Die Abrechnung selbst bleibt dort."],
  lernen: ["lernen", "Lernen", "Wiederkehrende Korrekturen werden nur mit Zustimmung zu Textbausteinen, die das System künftig berücksichtigt."],
  raeume: ["mikro", "Räume & Mikros", "Pro Raum entweder ein iPad oder ein iMac, dazu zwei Funk-Ansteckmikrofone. Hier werden Raumgeräte gekoppelt und die Mikros getestet."],
};

function macPlatzhalter(id) {
  const [sym, h, text] = PLATZHALTER[id];
  return brotkrumen([[h]]) + titel(sym, h, esc(text)) + `<div class="platzhalter-seite"><h2>In der Vorschau nicht ausgebaut</h2><p>Probier stattdessen Kalender, Patient:innen, Freigaben, Aufgaben oder Einstellungen.</p></div>`;
}

function nachAufnahmeWahl(gross = false) {
  const u = person(ich());
  if (!u.arzt) return `<p class="gedaempft">Für ${u.rolle} gibt es hier keine Einstellungen. Was nach der Aufnahme passiert, stellt jede Ärztin und jeder Arzt selbst ein.</p>`;
  const w = Z.nachAufnahme[u.id];
  const option = (id, text, unter) => `<button class="wahl ${gross ? "gross" : ""} ${w === id ? "aktiv" : ""}" data-aktion="nachAufnahme" data-wert="${id}" aria-pressed="${w === id}"><span class="wahl-punkt"></span><span><b>${text}</b><small>${unter}</small></span></button>`;
  return `<div class="wahl-gruppe" role="radiogroup" aria-label="Nach der Aufnahme">
    ${option("gleich", "Gleich am Gerät im Raum prüfen und freigeben", "Nach dem Stopp öffnet sich der Eintrag am iPad oder iMac im Raum.")}
    ${option("spaeter", "Speichern, später am Mac prüfen", "Nach dem Stopp zurück zum Tagesplan. Der Eintrag wartet unter „Freigaben“.")}
  </div><p class="gedaempft">Gilt für ${esc(u.name)} auf allen Geräten der Praxis (iPad oder iMac im Raum). Ein erledigter Termin lässt sich im Tagesplan jederzeit wieder öffnen.</p>`;
}

function macEinstellungen() {
  let html = brotkrumen([["Einstellungen"]]);
  html += titel("einstellungen", "Einstellungen", "Darstellung der Praxis und was nach der Aufnahme passiert.");
  html += `<div class="einstellungen-raster"><div class="kachel"><div class="kachel-titel">${ico("mikro")}Nach der Aufnahme · ${esc(person(ich()).name)}</div>${nachAufnahmeWahl()}</div>`;
  html += `<div class="kachel"><div class="kachel-titel">${ico("einstellungen")}Praxis-Darstellung</div><p class="gedaempft">Logo, Name und eine Akzentfarbe. Statusfarben bleiben überall gleich. Beide Praxen sind erfunden.</p><div class="theming">`;
  for (const [id, p] of Object.entries(PRAXEN)) {
    html += `<button class="theming-karte ${Z.praxis === id ? "aktiv" : ""}" data-aktion="praxis" data-wert="${id}" style="--akzent:${p.farben[0]}">
      <span class="praxis-logo">${esc(p.logo)}</span><span><b>${esc(p.name)}</b><span>${esc(p.ort)} · ${p.farbname} ${p.farben[0]}</span></span></button>`;
  }
  html += `</div></div></div>`;
  return html;
}

/* ----- iMac im Raum: Behandlungsraum im Stil „Klar“ ----- */
function imacRaum() {
  const r = Z.raum.imac;
  const plan = tagesplan(2);
  if (!r.gewaehlt) r.gewaehlt = (plan.jetzt[0] || plan.spaeter[0] || plan.erledigt[0]).id;
  let html = brotkrumen([["Behandlungsraum"], ["Raum 2"]], `<span class="kopf-info">iMac im Raum · ${esc(person(r.user).name)}</span>`);
  html += titel("mikro", "Raum 2", `${DATUM} · Dr. Max Muster · iMac im Raum`);

  if (r.ansicht === "eintrag") {
    const e = eintragZuTermin(r.gewaehlt);
    if (e) {
      return html + `<div class="raum-zurueck"><button class="knopf" data-aktion="zurueckTag">${ico("links")}Tagesplan</button></div>` + eintragPanelMac(e);
    }
    r.ansicht = "tag";
  }
  const gruppe = (titel, liste) => (liste.length ? `<div class="nav-gruppe">${titel}</div>` + liste.map((t) => {
    const s = status(t);
    const b = s === "geplant" ? (plan.jetzt.includes(t) && t.slot > JETZT ? badge("info", "Als Nächstes") : "") : statusBadge(t);
    return `<button class="liste-karte ${t.id === r.gewaehlt ? "aktiv" : ""}" data-aktion="waehlen" data-id="${t.id}"><b>${esc(t.name)}</b><span class="zeit zahl">${SLOTS[t.slot]}</span><small>${esc(t.was)}</small>${b}</button>`;
  }).join("") : "");
  html += `<div class="freigabe-raster"><div class="liste-karten">${gruppe("Jetzt", plan.jetzt)}${gruppe("Später", plan.spaeter)}${gruppe("Erledigt", plan.erledigt)}</div>`;
  html += `<section class="eintrag-panel raum-panel">${imacRechts()}</section></div>`;
  return html;
}

function imacRechts() {
  const r = Z.raum.imac;
  const t = termin(r.gewaehlt);
  const s = status(t);
  if (r.ansicht === "aufnahme" && t.status === "aufnahme") {
    return `<div class="eintrag-kopf"><div><h2>${esc(t.name)}</h2><p>${esc(t.was)} · ${SLOTS[t.slot]}–${bisZeit(t)}</p></div>${r.pausiert ? badge("neutral", "Pausiert") : badge("aufnahme", "Aufnahme läuft (simuliert)")}</div>
      <div class="raum-aufnahme">
        <div class="aufnahme-zeit mac zahl" id="zeit-imac">${zeit(r.sekunden)}</div>
        ${pegelZeilen("imac")}
        <p class="gedaempft">Eingang: DJI Mic 2 (Stereo, nachgestellt). Anderes Mikrofon unter Systemeinstellungen › Ton › Eingabe.</p>
      </div>
      <div class="eintrag-fuss"><button class="link-knopf rot" data-aktion="verwerfen">Verwerfen …</button><p></p>
        <button class="knopf gross" data-aktion="pause">${ico(r.pausiert ? "abspielen" : "pause")}${r.pausiert ? "Weiter" : "Pause"}</button>
        <button class="knopf gross stopp" data-aktion="beenden">${ico("stopp")}Beenden</button></div>`;
  }
  if (r.ansicht === "verarbeitung" && t.status === "verarbeitung") {
    return `<div class="eintrag-kopf"><div><h2>${esc(t.name)}</h2><p>${esc(t.was)}</p></div>${badge("neutral", "Wird erstellt")}</div><div class="eintrag-koerper">${verarbeitungSchritte("imac")}</div>`;
  }
  let aktion;
  if (s === "geplant") {
    aktion = `<p>Vor dem Start: Beide Sender eingeschaltet und angesteckt?</p><button class="knopf primaer gross" data-aktion="aufnahmeStart" data-id="${t.id}">${ico("mikro")}Aufnahme starten</button>`;
  } else if (s === "einwilligung") {
    aktion = `<p>Ohne gültige Einwilligung keine Aufnahme. Bitte am Empfang erfassen.</p><button class="knopf primaer gross" disabled>${ico("mikro")}Aufnahme starten</button>`;
  } else if (eintragZuTermin(t.id)) {
    aktion = `<p>${s === "freigegeben" ? "Freigegeben." : "Der Eintrag wartet auf Prüfung und Freigabe."}</p><button class="knopf primaer gross" data-aktion="eintragOeffnen" data-id="${t.id}">${ico("freigabe")}Eintrag öffnen</button>`;
  } else {
    aktion = `<p>Erledigt.</p>`;
  }
  return `<div class="eintrag-kopf"><div><h2>${esc(t.name)}</h2><p>${esc(t.was)} · ${SLOTS[t.slot]}–${bisZeit(t)} · ${esc(person(t.behandler).name)}</p></div>${s === "geplant" ? "" : statusBadge(t)}</div>
    <div class="eintrag-koerper"><div class="feld"><span>Behandlung</span><span>${esc(t.was)}</span><span></span></div>
      <div class="feld"><span>Einwilligung</span><span>${s === "einwilligung" ? badge("offen", "Fehlt") : badge("ok", "Aufnahme erlaubt")}</span><span></span></div>
      <div class="feld"><span>Letztes Mal</span><span>${letztesMal(t)}</span><span></span></div>
      <div class="feld"><span>Nach der Aufnahme</span><span>${einstellungsText(t.behandler)}</span><span></span></div></div>
    <div class="eintrag-fuss">${aktion}</div>`;
}

// Kurzfassung vom letzten freigegebenen Eintrag (Ärzt:innen und Assistenz, ohne Zitat)
const letztesMal = (t) => (t.letzter ? `<span class="letztes">${esc(t.letzter.text)}<small>${esc(t.letzter.datum)} · ${esc(t.letzter.wer)}</small></span>` : "–");

const einstellungsText = (id) => (Z.nachAufnahme[id] === "gleich" ? "gleich hier prüfen und freigeben" : "speichern, später am Mac") + ` <span class="gedaempft">(Einstellung von ${esc(person(id).name)})</span>`;

function pegelZeilen(geraet) {
  return `<div class="pegel-liste">
    <div class="pegel-zeile">${ico("mikro")}<span>Sender 1 · Ärzt:in</span><div class="pegel-balken"><i id="pegel-${geraet}-1"></i></div>${badge("ok", "Gut")}</div>
    <div class="pegel-zeile">${ico("mikro")}<span>Sender 2 · Patient:in</span><div class="pegel-balken"><i id="pegel-${geraet}-2"></i></div>${badge("ok", "Gut")}</div>
  </div>`;
}

const SCHRITTE = ["Rest übertragen", "Gesprochenes erkannt", "Sprecher:innen getrennt", "Eintrag nach festem Schema erstellt", "Leistungen nach Regeln vorgeschlagen"];
function verarbeitungSchritte(geraet) {
  const r = Z.raum[geraet];
  return `<p class="gedaempft">Der Entwurf wird erstellt. Das dauert meist unter einer Minute und passiert lokal am Praxisserver. Hier ist es nur nachgestellt.</p>
    <div class="schritte">${SCHRITTE.map((s, i) => `<div class="schritt">${s}<span class="status">${i < r.schritt ? badge("ok", "Fertig") : i === r.schritt ? '<span class="kreisel" aria-label="läuft"></span>' : ""}</span></div>`).join("")}</div>`;
}

function macAnmeldung() {
  const r = Z.raum.imac;
  const p = praxis();
  const gew = person(r.person);
  return `<div class="mac-anmeldung"><div class="anmelde-karte">
    <div class="ipad-praxis" style="justify-content:center"><span class="praxis-logo">${esc(p.logo)}</span>${esc(p.name)} · Raum 2</div>
    <h1>Wer bist du?</h1>
    <div class="anmelde-personen">${PERSONEN.map((x) => `<button class="anmelde-person ${x.id === r.person ? "aktiv" : ""}" data-aktion="person" data-wert="${x.id}" aria-pressed="${x.id === r.person}"><span class="avatar">${initialen(x.name)}</span><b>${esc(x.name)}</b><small>${x.rolle}</small></button>`).join("")}</div>
    ${gew ? `<form class="pin-form" data-form="anmelden"><label for="pin-mac">PIN für ${esc(gew.name)}</label><input id="pin-mac" name="pin" type="password" inputmode="numeric" maxlength="6" autocomplete="off" placeholder="6 Ziffern" required pattern="[0-9]{6}"><button class="knopf primaer" type="submit">Anmelden</button></form><p class="gedaempft">Jede sechsstellige PIN passt. In echt geht nach der ersten Anmeldung auch Touch ID.</p>` : `<p class="gedaempft">Am iMac im Raum meldet man sich mit Personenkachel und PIN an.</p>`}
  </div></div>`;
}

function renderMac() {
  if (Z.geraet === "imac" && !Z.raum.imac.user) return macAnmeldung();
  const a = M().ansicht;
  const inhalt =
    a === "raum" ? imacRaum() :
    a === "kalender" ? macKalender() :
    a === "freigaben" ? macFreigaben() :
    a === "patienten" ? macPatienten() :
    a === "akte" ? macAkte() :
    a === "uebersicht" ? macUebersicht() :
    a === "einstellungen" ? macEinstellungen() :
    a === "aufgaben" ? macAufgaben() :
    macPlatzhalter(a);
  return `<div class="mac-app">${macSeitenleiste()}<main class="inhalt">${inhalt}</main></div>`;
}

/* ---------- iPad „Apple-Standard“ ---------- */
function ipadAnmeldung() {
  const r = Z.raum.ipad;
  const p = praxis();
  const gew = person(r.person);
  return `<div class="anmeldung">
    <div class="ipad-praxis"><span class="praxis-logo">${esc(p.logo)}</span>${esc(p.name)} · Raum 1</div>
    <div class="personen">${PERSONEN.map((x) => `<button class="person ${x.id === r.person ? "aktiv" : ""}" data-aktion="person" data-wert="${x.id}" aria-pressed="${x.id === r.person}"><span class="rund">${initialen(x.name)}</span>${esc(x.name)}</button>`).join("")}</div>
    <div class="pin-text">${gew ? `Code für ${esc(gew.name)} eingeben` : "Wer bist du? Tippe auf deinen Namen."}</div>
    ${tastenfeld(r.pin, !gew)}
  </div>`;
}

function tastenfeld(pin, gesperrt) {
  return `<div class="punkte" aria-label="${pin.length} von 6 Ziffern">${[0, 1, 2, 3, 4, 5].map((i) => `<i class="${i < pin.length ? "voll" : ""}"></i>`).join("")}</div>
    <div class="tasten">${[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `<button class="taste" data-aktion="ziffer" data-wert="${n}" ${gesperrt ? "disabled" : ""}>${n}</button>`).join("")}
      <span></span><button class="taste" data-aktion="ziffer" data-wert="0" ${gesperrt ? "disabled" : ""}>0</button><button class="taste-text" data-aktion="loeschen">Löschen</button></div>`;
}

function ipadTag() {
  const r = Z.raum.ipad;
  const p = praxis();
  const plan = tagesplan(1);
  if (!r.gewaehlt) r.gewaehlt = (plan.jetzt[0] || plan.spaeter[0] || plan.erledigt[0]).id;
  const u = person(r.user);
  const zeile = (t) => {
    const s = status(t);
    const gew = t.id === r.gewaehlt;
    let rechts = "";
    if (s !== "geplant") rechts = statusBadge(t, true);
    else if (plan.jetzt.includes(t) && t.slot > JETZT) rechts = gew ? '<span class="naechste">Nächste</span>' : badge("info", "Als Nächstes");
    return `<button class="gruppe-zeile ${gew ? "gewaehlt" : ""}" data-aktion="waehlen" data-id="${t.id}"><span class="zeit zahl">${SLOTS[t.slot]}</span><span><b>${esc(t.name)}</b><small>${esc(t.was)}</small></span>${rechts}</button>`;
  };
  const gruppe = (titel, liste) => (liste.length ? `<div class="gruppe-titel">${titel}</div><div class="gruppe">${liste.map(zeile).join("")}</div>` : "");
  const links = `<div class="ipad-praxis"><span class="praxis-logo">${esc(p.logo)}</span>${esc(p.name)}<button class="ipad-avatar" data-aktion="ipadMenue" title="${esc(u.name)}: Einstellungen und Abmelden" aria-label="Einstellungen und Abmelden">${initialen(u.name)}</button></div>
    <div class="ipad-gross">Heute</div><div class="ipad-unter">${DATUM.replace(" 2026", "")} · Raum 1</div>
    ${gruppe("Jetzt", plan.jetzt)}${gruppe("Später", plan.spaeter)}${gruppe("Erledigt", plan.erledigt)}`;

  const t = termin(r.gewaehlt);
  const s = status(t);
  const kontext = plan.jetzt.includes(t) && s === "geplant" ? `${SLOTS[t.slot]} · ${t.slot > JETZT ? "Als Nächstes" : "Jetzt"}` : `${SLOTS[t.slot]} · ${s === "freigabe" ? "In Freigabe" : STATUS[s][1]}`;
  let fuss;
  if (s === "geplant") {
    fuss = `<p class="ipad-hinweis">Vor dem Start: Beide Sender eingeschaltet und angesteckt?</p><button class="ipad-haupt" data-aktion="aufnahmeStart" data-id="${t.id}">${ico("mikro")}Aufnahme starten</button>`;
  } else if (s === "einwilligung") {
    fuss = `<p class="ipad-hinweis">Ohne gültige Einwilligung keine Aufnahme. Bitte am Empfang erfassen.</p><button class="ipad-haupt" disabled>${ico("mikro")}Aufnahme starten</button>`;
  } else if (eintragZuTermin(t.id)) {
    fuss = `<button class="ipad-haupt" data-aktion="eintragOeffnen" data-id="${t.id}">${ico("freigabe")}${s === "freigegeben" ? "Eintrag ansehen" : "Eintrag prüfen"}</button>`;
  } else {
    fuss = "";
  }
  const rechts = `<div class="ipad-kontext">${kontext}</div><div class="ipad-name">${esc(t.name)}</div>
    <div class="info-gruppe">
      <div class="z"><span>Behandlung</span><span>${esc(t.was)}</span></div>
      <div class="z"><span>Einwilligung</span><span>${s === "einwilligung" ? badge("offen", "Fehlt") : badge("ok", "Aufnahme erlaubt")}</span></div>
      <div class="z"><span>Letztes Mal</span><span>${letztesMal(t)}</span></div>
      <div class="z"><span>Nach der Aufnahme</span><span>${einstellungsText(t.behandler)}</span></div>
    </div>
    <div class="ipad-fuss">${fuss}</div>`;
  return `<div class="ipad-geteilt"><aside class="ipad-links">${links}</aside><section class="ipad-rechts">${rechts}</section></div>`;
}

function ipadAufnahme() {
  const r = Z.raum.ipad;
  const t = termin(r.gewaehlt);
  return `<div class="ipad-voll">
    <div class="aufnahme-kopf"><span>Raum 1 · ${esc(person(t.behandler).name)}</span>${r.pausiert ? badge("neutral", "Pausiert") : badge("aufnahme", "Aufnahme läuft (simuliert)")}</div>
    <div class="aufnahme-name">${esc(t.name)}</div><div class="aufnahme-was">${esc(t.was)}</div>
    <div class="aufnahme-zeit zahl" id="zeit-ipad">${zeit(r.sekunden)}</div>
    <div class="ipad-pegel">${pegelZeilen("ipad")}</div>
    <button class="ipad-verwerfen" data-aktion="verwerfen">Aufnahme verwerfen</button>
    <div class="aufnahme-knoepfe">
      <button class="knopf-pause" data-aktion="pause">${ico(r.pausiert ? "abspielen" : "pause")}${r.pausiert ? "Weiter" : "Pause"}</button>
      <button class="knopf-stopp" data-aktion="beenden">${ico("stopp")}Beenden</button>
    </div>
  </div>`;
}

function ipadVerarbeitung() {
  const t = termin(Z.raum.ipad.gewaehlt);
  return `<div class="ipad-voll"><div class="verarbeitung"><h2>Eintrag für ${esc(t.name)}</h2>${verarbeitungSchritte("ipad")}</div></div>`;
}

function ipadEintrag() {
  const r = Z.raum.ipad;
  const t = termin(r.gewaehlt);
  const e = eintragZuTermin(t.id);
  if (!e) { r.ansicht = "tag"; return ipadTag(); }
  const darf = istBehandler(e) && e.status === "offen";
  const rf = rueckfrageOffen(e);
  const felder = e.felder.map((f, i) => `<div class="z ${f.titel === "Kurzfassung" ? "kurz" : ""}"><div class="z-text"><small>${esc(f.titel)}</small>${esc(f.wert)}${f.geaendert ? " " + badge("info", "geändert") : ""}${f.zitat && istArzt() ? `<span class="zitat">„${esc(f.zitat)}“</span>` : ""}</div>${darf ? `<button class="ipad-link" data-aktion="bearbeiten" data-id="${e.id}" data-wert="${i}">Bearbeiten</button>` : ""}</div>`).join("");
  let fuss;
  if (e.status === "uebergeben") fuss = `<p class="ipad-hinweis">Übergeben. Das Audio ist gelöscht.</p>`;
  else if (e.status === "freigegeben") fuss = `<p class="ipad-hinweis">Freigegeben. Der Kartei-Text wird am Mac in die Ordinationssoftware eingefügt.</p>`;
  else if (!istBehandler(e)) fuss = `<p class="ipad-hinweis">Nur ${esc(person(e.behandler).name)} kann freigeben.</p>`;
  else fuss = `${rf ? `<p class="ipad-hinweis">${offeneRf(e).length === 1 ? "Freigabe möglich, sobald die Rückfrage beantwortet ist." : "Freigabe möglich, sobald alle Rückfragen beantwortet sind."}</p>` : ""}<div class="ipad-eintrag-knoepfe"><button class="ipad-haupt" data-aktion="freigeben" data-id="${e.id}" ${rf ? "disabled" : ""}>${ico("schloss")}Mit PIN freigeben</button><button class="ipad-neben" data-aktion="spaeterMac">Später am Mac</button></div>`;
  return `<div class="ipad-eintrag">
    <div class="ipad-navleiste"><button data-aktion="zurueckTag">${ico("links")}Heute</button><span class="mitte">Eintrag</span>${istArzt() ? `<button data-aktion="anhoeren">Nachhören</button>` : '<span class="platz"></span>'}</div>
    <div class="ipad-eintrag-koerper">
      <div class="ipad-name">${esc(t.name)}</div>
      <div class="ipad-unter">${esc(t.was)} · ${e.dauer} · Raum 1 · ${esc(person(e.behandler).name)}</div>
      ${rueckfrageBloecke(e, true)}
      <div class="gruppe-titel">Text</div><div class="gruppe ipad-felder">${felder}</div>
      <div class="gruppe-titel">Leistungen</div><div class="gruppe ipad-felder"><div class="z"><div class="z-text">${leistungsZeilen(e)}</div></div></div>
      <div class="gruppe-titel">Aufgaben für die Assistenz</div><div class="gruppe ipad-felder">${aufgabenZeilen(e, true)}</div>
      <p class="ipad-hinweis klein">Die Assistenz sieht die Aufgaben erst nach der Freigabe, ohne Zitat und ohne Transkript.</p>
    </div>
    <div class="ipad-eintrag-fuss">${fuss}</div>
  </div>`;
}

function renderIpad() {
  const a = Z.raum.ipad.ansicht;
  if (a === "anmeldung") return ipadAnmeldung();
  if (a === "aufnahme") return ipadAufnahme();
  if (a === "verarbeitung") return ipadVerarbeitung();
  if (a === "eintrag") return ipadEintrag();
  return ipadTag();
}

/* ---------- Tipps ---------- */
function tippText() {
  if (Z.geraet === "ipad" || (Z.geraet === "imac" && (!Z.raum.imac.user || M().ansicht === "raum"))) {
    const r = R();
    const geraet = Z.geraet === "ipad" ? "iPad" : "iMac";
    const a = r.ansicht;
    if (a === "anmeldung") return r.person ? (Z.geraet === "ipad" ? "Jeder sechsstellige Code passt." : "Jede sechsstellige PIN passt, dann Enter.") : `Raum ${r.raum} hat ein <strong>${geraet}</strong>. Jeder Raum hat entweder ein iPad oder einen iMac, beide können dasselbe. <strong>Wähle eine Person.</strong>`;
    if (a === "aufnahme") return "Es wird <strong>nichts</strong> aufgenommen, die Pegel sind nur Animation. Pause hält das Mikrofon an. Tippe auf <strong>Beenden</strong>, wenn die Behandlung „fertig“ ist.";
    if (a === "verarbeitung") return "Aus dem Gespräch wird ein strukturierter Eintrag. Das System schlägt keine Behandlung vor, es schreibt nur auf, was gesagt wurde.";
    if (a === "eintrag") {
      const e = eintragZuTermin(r.gewaehlt);
      if (e && !istBehandler(e)) return "Du bist nicht die behandelnde Person: Du siehst den Entwurf, aber kein Transkript, und kannst weder antworten noch freigeben.";
      if (rueckfrageOffen(e)) return "Unklares wird <strong>nicht geraten</strong>: Das System fragt nach und zeigt das wörtliche Zitat. Texte lassen sich bearbeiten, Leistungen streichen.";
      if (e && e.status !== "offen") return Z.geraet === "ipad" ? "Fertig. Der Kartei-Text wird am Mac eingefügt: Wechsle oben auf <strong>Mac · Zentrale</strong>." : "Freigegeben. Jetzt Kartei-Text kopieren, in die Ordinationssoftware einfügen und „Eingefügt“ bestätigen. Danach wird das Audio gelöscht.";
      return Z.geraet === "ipad" ? "Am iPad wird immer mit PIN freigegeben. Oder: später in Ruhe am Mac." : "Am iMac mit Touch ID oder PIN freigeben.";
    }
    const t = termin(r.gewaehlt);
    const s = status(t);
    const vorlage = Z.geraet === "ipad" ? "t4" : "t8";
    const nameV = Z.geraet === "ipad" ? "Anna Muster" : "Paul Probe";
    if (s === "geplant" && t.id === vorlage) return `${nameV} ist dran. <strong>Starte die Aufnahme</strong>, das Mikrofon deines Geräts wird nicht benutzt. Danach gilt die Einstellung von ${esc(person(t.behandler).name)}: ${Z.nachAufnahme[t.behandler] === "gleich" ? "gleich hier prüfen" : "später am Mac"}.`;
    if (s === "einwilligung") return "Ohne Einwilligung geht keine Aufnahme. Das Raumgerät sperrt den Start.";
    return `Durchgespielt ist ${nameV} um 09:30. Erledigte Termine lassen sich jederzeit wieder öffnen.`;
  }
  const a = M().ansicht;
  if (a === "kalender") return "Die Zentrale: Räume als Spalten, Status pro Termin. Raum 1 hat ein iPad, Raum 2 einen iMac. <strong>Klick auf einen Termin</strong> oder auf „Warten auf Freigabe“.";
  if (a === "freigaben") {
    const e = M().eintrag && eintrag(M().eintrag);
    if (e && !istBehandler(e) && e.status === "offen") return `Nur ${esc(person(e.behandler).name)} darf antworten und freigeben. <strong>Klick unten links auf die Person</strong>, um zu wechseln.`;
    if (e && rueckfrageOffen(e)) return "Jedes Feld zeigt sein Zitat aus dem Gespräch. Die Freigabe bleibt gesperrt, bis die <strong>Rückfrage</strong> beantwortet ist. Stift = Text bearbeiten.";
    if (e && e.status === "offen" && e.aufgaben.length) return "Oben die <strong>Kurzfassung</strong>, die beim nächsten Termin unter „Letztes Mal“ steht. Unten die Aufgaben: Sie gehen erst mit der Freigabe an die Assistenz.";
    if (e && e.status === "freigegeben") return "Kartei-Text kopieren, in die Ordinationssoftware einfügen, „Eingefügt“ bestätigen. Das darf auch die Assistenz.";
    return "Freigeben heißt: Die behandelnde Ärztin bestätigt genau diesen Stand. Touch ID und PIN sind hier nur nachgestellt.";
  }
  if (a === "akte") return "Die Akte als Kacheln: Stammdaten, Einwilligung, Termine, Zahnschema, Leistungen, Einträge. Alle Angaben sind erfunden.";
  if (a === "aufgaben") return "Aufgaben für die Assistenz entstehen nur aus Gesagtem und erst nach der Freigabe. <strong>Hake eine ab.</strong> Ohne Zitat, ohne Transkript; Termine sind nur Vorschläge.";
  if (a === "einstellungen") return "Pro Ärztin oder Arzt: Was passiert nach der Aufnahme? Dazu die Darstellung der Praxis. <strong>Wähle die zweite Praxis</strong>, um das Theming zu sehen.";
  return "Durchgespielt sind Kalender, Patient:innen (Anna Muster), Freigaben, Aufgaben und Einstellungen.";
}

/* ---------- Darstellung ---------- */
const geraetEl = document.getElementById("geraet");
const tippEl = document.getElementById("tipp");

function farbenSetzen() {
  const [a, d, t, w] = praxis().farben;
  const r = document.documentElement.style;
  r.setProperty("--akzent", a);
  r.setProperty("--akzent-dunkel", d);
  r.setProperty("--akzent-toenung", t);
  r.setProperty("--akzent-weich", w);
}

const GERAETE = { ipad: "iPad im Behandlungsraum 1", imac: "iMac im Behandlungsraum 2", zentrale: "Mac in der Zentrale" };
function render() {
  farbenSetzen();
  geraetEl.className = "geraet " + (Z.geraet === "ipad" ? "ipad" : "mac");
  geraetEl.setAttribute("aria-label", GERAETE[Z.geraet] + " (Vorschau)");
  geraetEl.innerHTML = `<div class="bildschirm">${Z.geraet === "ipad" ? renderIpad() : renderMac()}</div>`;
  for (const id of Object.keys(GERAETE)) document.getElementById("tab-" + id).setAttribute("aria-selected", String(Z.geraet === id));
  tippEl.innerHTML = `<span class="tipp-marke">Tipp</span><span>${tippText()}</span>`;
  skalieren();
  if (document.getElementById("dialog").hidden) {
    const fokus = geraetEl.querySelector("#pin-mac, .anderer input");
    if (fokus) fokus.focus();
  }
}

function skalieren() {
  const buehne = document.getElementById("buehne").getBoundingClientRect();
  const w = Z.geraet === "ipad" ? 1180 : 1440;
  const h = Z.geraet === "ipad" ? 820 : 900;
  const s = Math.min((buehne.width - 32) / w, (buehne.height - 32) / h, 1);
  geraetEl.style.transform = `translate(-50%, -50%) scale(${Math.max(s, 0.2)})`;
}
window.addEventListener("resize", skalieren);

let meldungUhr = null;
function meldung(text) {
  const el = document.getElementById("meldung");
  el.textContent = text;
  el.hidden = false;
  clearTimeout(meldungUhr);
  meldungUhr = setTimeout(() => (el.hidden = true), 3800);
}

let dialogZustand = null;
function dialog(html, zustand = null) {
  const el = document.getElementById("dialog");
  el.innerHTML = html;
  el.hidden = false;
  dialogZustand = zustand;
  const ziel = el.querySelector("textarea, input, .dialog-fuss .primaer, button");
  if (ziel) ziel.focus();
}
function dialogZu() {
  document.getElementById("dialog").hidden = true;
  dialogZustand = null;
}

function ueberDialog() {
  dialog(`<div class="dialog" role="dialog" aria-modal="true" aria-labelledby="ueber-titel">
    <h2 id="ueber-titel">Chairside – klickbare Vorschau</h2>
    <p>Chairside soll Zahnarztpraxen die Dokumentation abnehmen: Das Behandlungsgespräch wird lokal in der Praxis aufgezeichnet, daraus entsteht ein strukturierter Karteieintrag, die Ärztin prüft und gibt frei. Unklares wird nicht geraten, sondern als Rückfrage mit Zitat gezeigt.</p>
    <p><strong>Diese Seite ist nur eine Vorschau</strong>, kein Produkt. Das echte Chairside entsteht als native App für iPad und Mac und läuft komplett in der Praxis. Oben wählst du das Gerät: das iPad in Raum 1, den iMac in Raum 2 oder den Mac in der Zentrale.</p>
    <ul>
      <li>Alle Namen, Daten, Zitate und Positionsnummern sind <strong>erfunden</strong>. Ähnlichkeiten mit echten Personen sind zufällig.</li>
      <li>Es wird <strong>nichts aufgenommen</strong>, keine KI läuft, nichts wird gespeichert oder gesendet. Keine Cookies, keine Tracker, keine externen Schriften.</li>
      <li>Kein Medizinprodukt, nicht für den Einsatz mit echten Patientendaten.</li>
    </ul>
    <p style="font-size:13.5px;color:#66706A">© 2026 PuffyBooy. Alle Rechte vorbehalten. <a href="https://github.com/PuffyBooy/Chairside" rel="noopener">Quelltext auf GitHub</a>.</p>
    <div class="dialog-fuss"><button class="knopf primaer" data-aktion="dialogZu">Vorschau ansehen</button></div>
  </div>`);
}

/* Freigabe: iPad immer mit PIN; Mac mit Touch ID oder PIN */
function freigabeDialog(e, mitPin = Z.geraet === "ipad") {
  const satz = `Mit ${Z.geraet === "ipad" ? "deinem Code" : "deiner PIN"} unterschreibst du genau diesen Stand des Eintrags für ${esc(e.name)}.`;
  if (mitPin && Z.geraet === "ipad") {
    const pin = (dialogZustand && dialogZustand.pin) || "";
    dialog(`<div class="dialog pin-dialog" role="dialog" aria-modal="true" aria-labelledby="fg-titel">
      <h2 id="fg-titel">Freigeben</h2><p>${satz}</p>${tastenfeld(pin, false)}
      <div class="dialog-fuss"><button class="knopf" data-aktion="dialogZu">Abbrechen</button></div></div>`, { art: "pin", eintrag: e.id, pin });
    return;
  }
  if (mitPin) {
    dialog(`<div class="dialog touch" role="dialog" aria-modal="true" aria-labelledby="fg-titel">
      <h2 id="fg-titel">Eintrag für ${esc(e.name)} freigeben</h2><p>${satz}</p>
      <form class="pin-form" data-form="freigabePin"><input name="pin" type="password" inputmode="numeric" maxlength="6" autocomplete="off" placeholder="PIN, 6 Ziffern" required pattern="[0-9]{6}" aria-label="PIN"><button class="knopf primaer" type="submit">Freigeben</button></form>
      <div class="dialog-fuss" style="justify-content:center"><button class="knopf" data-aktion="dialogZu">Abbrechen</button></div></div>`, { art: "macpin", eintrag: e.id });
    return;
  }
  dialog(`<div class="dialog touch" role="dialog" aria-modal="true" aria-labelledby="fg-titel" id="bio">
    ${ico("finger", "ico fingerabdruck")}
    <h2 id="fg-titel">Eintrag für ${esc(e.name)} freigeben</h2>
    <p>Touch ID: ${esc(person(ich()).name)}.<br><small style="color:#66706A">In der Vorschau nur nachgestellt.</small></p>
    <div class="dialog-fuss" style="justify-content:center">
      <button class="knopf" data-aktion="mitPin">Mit PIN</button>
      <button class="knopf primaer" data-aktion="bioOk">Finger auflegen (simuliert)</button>
    </div></div>`, { art: "touch", eintrag: e.id });
}

function bearbeitenDialog(e, i) {
  const f = e.felder[i];
  dialog(`<div class="dialog" role="dialog" aria-modal="true" aria-labelledby="bt-titel">
    <h2 id="bt-titel">${esc(f.titel)} bearbeiten</h2>
    ${f.zitat ? `<div class="gesagt"><small>Gesagt</small><span class="zitat">„${esc(f.zitat)}“</span></div>` : ""}
    <form data-form="bearbeiten"><label class="feld-label" for="bt-text">Text</label><textarea id="bt-text" name="text" rows="3">${esc(f.wert)}</textarea>
    <p class="gedaempft">Zahn und Flächen laufen über Rückfragen, damit die Leistungsregeln greifen.</p>
    <div class="dialog-fuss"><button class="knopf" type="button" data-aktion="dialogZu">Abbrechen</button><button class="knopf primaer" type="submit">Speichern</button></div></form>
  </div>`, { art: "bearbeiten", eintrag: e.id, feld: i });
}

function personDialog() {
  if (Z.geraet === "imac") {
    Z.raum.imac = { ...raumGeraet(2), gewaehlt: Z.raum.imac.gewaehlt };
    M().ansicht = "raum";
    meldung("Abgemeldet.");
    return;
  }
  dialog(`<div class="dialog" role="dialog" aria-modal="true" aria-labelledby="pw-titel">
    <h2 id="pw-titel">Person wechseln</h2><p>In echt meldet man sich ab und mit eigener PIN oder Touch ID an. Hier reicht ein Klick.</p>
    <div class="anmelde-personen">${PERSONEN.map((x) => `<button class="anmelde-person ${x.id === ich() ? "aktiv" : ""}" data-aktion="zentraleAls" data-wert="${x.id}"><span class="avatar">${initialen(x.name)}</span><b>${esc(x.name)}</b><small>${x.rolle}</small></button>`).join("")}</div>
    <div class="dialog-fuss"><button class="knopf" data-aktion="dialogZu">Abbrechen</button></div></div>`);
}

function ipadMenue() {
  const u = person(ich());
  dialog(`<div class="dialog ipad-blatt" role="dialog" aria-modal="true" aria-labelledby="ie-titel">
    <h2 id="ie-titel">Einstellungen</h2>
    <div class="gruppe-titel">Konto</div><div class="gruppe ipad-felder"><div class="z"><div class="z-text"><small>Angemeldet</small>${esc(u.name)} · ${u.rolle}</div></div></div>
    <div class="gruppe-titel">Nach der Aufnahme</div>${nachAufnahmeWahl(true)}
    <div class="dialog-fuss"><button class="knopf" data-aktion="abmelden">Abmelden</button><button class="knopf primaer" data-aktion="dialogZu">Fertig</button></div></div>`, { art: "ipadMenue" });
}

/* ---------- Aufnahme-Simulation (pro Raumgerät) ---------- */
function aufnahmeStarten(g) {
  stoppeUhren(g);
  const r = Z.raum[g];
  uhren[g].zeit = setInterval(() => {
    if (r.pausiert || r.ansicht !== "aufnahme") return;
    r.sekunden += 1;
    const el = document.getElementById("zeit-" + g);
    if (el) el.textContent = zeit(r.sekunden);
  }, 1000);
  uhren[g].pegel = setInterval(() => {
    const t = Date.now() / 300;
    for (const k of [1, 2]) {
      const el = document.getElementById(`pegel-${g}-${k}`);
      if (!el) continue;
      const spricht = k === 1 ? Math.sin(t / 3) > -0.2 : Math.sin(t / 3) < 0.2;
      const v = r.pausiert ? 0 : (spricht ? 35 + Math.abs(Math.sin(t * 2.3 + k)) * 50 : 6 + Math.random() * 8) + Math.random() * 10;
      el.style.width = `${Math.min(v, 100).toFixed(0)}%`;
    }
  }, 120);
}
function stoppeUhren(g) {
  for (const u of Object.values(uhren[g])) clearInterval(u);
  uhren[g] = {};
}

function verarbeitungStarten(g) {
  stoppeUhren(g);
  const r = Z.raum[g];
  const tid = r.gewaehlt;
  r.schritt = 0;
  uhren[g].schritt = setInterval(() => {
    r.schritt += 1;
    if (r.schritt > SCHRITTE.length) {
      stoppeUhren(g);
      const t = termin(tid);
      if (!eintragZuTermin(tid)) Z.eintraege.unshift(VORLAGEN[tid]());
      t.status = "eintrag";
      if (Z.nachAufnahme[t.behandler] === "gleich") {
        r.ansicht = "eintrag";
      } else {
        r.ansicht = "tag";
        if (Z.geraet === g) meldung(`Gespeichert. ${person(t.behandler).name} prüft später am Mac unter „Freigaben“.`);
        const plan = tagesplan(r.raum);
        if (plan.jetzt[0]) r.gewaehlt = plan.jetzt[0].id;
      }
    }
    if (Z.geraet === g || Z.geraet === "zentrale") render();
  }, 800);
}

/* ---------- Aktionen ---------- */
// Neue Befunde kommen hinter den letzten Befund (die Kurzfassung steht oben)
function nachBefund(e) {
  let n = -1;
  e.felder.forEach((f, i) => { if (f.titel.startsWith("Befund")) n = i; });
  return n >= 0 ? n + 1 : 1;
}

function antwortGeben(e, i, j, freitext) {
  const r = e.rueckfragen[i];
  const a = j === null ? null : r.antworten[j];
  if (a && a.anderer) {
    Z.anderer = { eintrag: e.id, rf: i };
    return;
  }
  Z.anderer = null;
  if (freitext !== undefined) {
    r.antwort = `Zahn ${freitext}`;
    e.felder.splice(nachBefund(e), 0, feld(`Befund ${freitext}`, "Auffällig laut Gespräch, nicht näher beschrieben", "…und der dahinter schaut a nit guat aus."));
    meldung(`Übernommen: Zahn ${freitext}`);
    return;
  }
  r.antwort = a.text;
  if (a.neuesFeld) e.felder.splice(nachBefund(e), 0, feld(...a.neuesFeld));
  if (a.entferne) e.felder = e.felder.filter((x) => x.titel !== a.entferne);
  if (a.aufgabe) {
    const auf = e.aufgaben.find((x) => x.art === "termin" && !x.vorschlag);
    if (auf) [auf.frist, auf.vorschlag] = a.aufgabe;
  }
  if (a.feld) {
    const f = e.felder.find((x) => x.titel === a.feld);
    if (f) f.wert = a.setze || f.wert + a.anhang;
  }
  meldung(a.feld || a.neuesFeld ? `Übernommen: ${a.text}` : "Wird nicht dokumentiert.");
}

function freigeben(e) {
  e.status = "freigegeben";
  e.aufgaben.forEach((a, n) => Z.aufgaben.push({ id: `${e.id}-${n}`, art: a.art, text: a.text, frist: a.frist, vorschlag: a.vorschlag, name: e.name, wer: e.behandler, datum: "08.12.2026", erledigt: false, neu: true }));
  if (Z.geraet === "ipad") {
    const r = Z.raum.ipad;
    r.ansicht = "tag";
    const plan = tagesplan(1);
    if (plan.jetzt[0]) r.gewaehlt = plan.jetzt[0].id;
    meldung(`Freigegeben. Der Kartei-Text wird am Mac eingefügt.${e.aufgaben.length ? ` ${e.aufgaben.length === 1 ? "Eine Aufgabe ging" : e.aufgaben.length + " Aufgaben gingen"} an die Assistenz.` : ""}`);
  } else {
    meldung(`Freigegeben. Jetzt Kartei-Text einfügen und bestätigen.${e.aufgaben.length ? ` ${e.aufgaben.length === 1 ? "Eine Aufgabe ging" : e.aufgaben.length + " Aufgaben gingen"} an die Assistenz.` : ""}`);
    if (M().ansicht === "freigaben") { M().filter = "freigegeben"; M().eintrag = e.id; }
  }
}

const AKTIONEN = {
  geraet(w) { Z.geraet = w; Z.anderer = null; document.getElementById("meldung").hidden = true; },
  neustart() { for (const g of ["ipad", "imac"]) stoppeUhren(g); const g = Z.geraet; Z = anfangsZustand(); Z.geraet = g; meldung("Vorschau zurückgesetzt."); },
  ueber() { ueberDialog(); return false; },
  dialogZu() { dialogZu(); },
  bioOk() {
    const el = document.querySelector("#bio");
    const e = eintrag(dialogZustand.eintrag);
    if (el) el.classList.add("ok");
    setTimeout(() => { dialogZu(); freigeben(e); render(); }, 450);
    return false;
  },
  mitPin() { freigabeDialog(eintrag(dialogZustand.eintrag), true); return false; },
  nicht() { meldung("Dieser Knopf ist in der Vorschau nicht belegt."); return false; },
  anhoeren() { meldung("In der Vorschau gibt es kein Audio. Nachhören dürfen nur Ärzt:innen; nach der Übergabe wird das Audio gelöscht."); return false; },
  nurAnna() { meldung("In der Vorschau ist nur die Akte von Anna Muster ausgefüllt."); return false; },
  personMenue() { personDialog(); },
  zentraleAls(w) { Z.mac.zentrale.user = w; dialogZu(); meldung(`Angemeldet als ${person(w).name}.`); },
  ipadMenue() { ipadMenue(); return false; },
  nachAufnahme(w) {
    Z.nachAufnahme[ich()] = w;
    if (dialogZustand && dialogZustand.art === "ipadMenue") ipadMenue();
  },

  // Mac
  mac(w) { M().ansicht = w; if (w === "freigaben") M().filter = "offen"; },
  akte() { M().ansicht = "akte"; },
  filter(w) { M().filter = w; M().eintrag = null; },
  eintrag(_, id) {
    const e = eintrag(id);
    M().ansicht = "freigaben";
    M().filter = e.status === "offen" ? "offen" : "freigegeben";
    M().eintrag = id;
  },
  termin(_, id) {
    const t = termin(id);
    const e = eintragZuTermin(id);
    if (e) return AKTIONEN.eintrag(null, e.id);
    if (t.patient) { M().ansicht = "akte"; return; }
    const s = status(t);
    meldung(`${t.name}, ${SLOTS[t.slot]}, ${t.was}: ${STATUS[s][1]}.${t.id === "t8" && s === "geplant" ? " Aufnehmen kannst du am iMac in Raum 2." : ""}`);
    return false;
  },
  praxis(w) { Z.praxis = w; },
  aufgabenFilter(w) { M().aufgabenErledigt = !!w; },
  aufgabe(_, id) {
    const a = Z.aufgaben.find((x) => x.id === id);
    a.erledigt = !a.erledigt;
    a.erledigtVon = a.erledigt ? ich() : null;
    a.neu = false;
    meldung(a.erledigt ? "Erledigt. Steht im Protokoll." : "Wieder offen.");
  },
  kopieren(_, id) {
    const text = karteiText(eintrag(id));
    if (navigator.clipboard) navigator.clipboard.writeText(text).catch(() => {});
    meldung("Kartei-Text kopiert. In echt jetzt in die Ordinationssoftware einfügen.");
    return false;
  },
  eingefuegt(_, id) {
    eintrag(id).status = "uebergeben";
    meldung("Übergeben. Das Audio ist gelöscht.");
  },

  // Eintrag (alle Geräte)
  antwort(w, id) { const [i, j] = w.split(":").map(Number); antwortGeben(eintrag(id), i, j); },
  streichen(w, id) { const l = eintrag(id).leistungen[Number(w)]; l.gestrichen = !l.gestrichen; },
  bearbeiten(w, id) { bearbeitenDialog(eintrag(id), Number(w)); return false; },
  freigeben(_, id) { freigabeDialog(eintrag(id)); return false; },

  // Raumgeräte (iPad und iMac)
  person(w) { R().person = w; R().pin = ""; },
  ziffer(w) {
    if (dialogZustand && dialogZustand.art === "pin") {
      const d = dialogZustand;
      if (d.pin.length >= 6) return false;
      d.pin += w;
      const e = eintrag(d.eintrag);
      freigabeDialog(e, true);
      if (d.pin.length === 6) setTimeout(() => { dialogZu(); freigeben(e); render(); }, 250);
      return false;
    }
    const r = R();
    if (!r.person || r.pin.length >= 6) return false;
    r.pin += w;
    if (r.pin.length === 6) {
      render();
      setTimeout(() => anmelden(), 250);
      return false;
    }
  },
  loeschen() {
    if (dialogZustand && dialogZustand.art === "pin") { dialogZustand.pin = dialogZustand.pin.slice(0, -1); freigabeDialog(eintrag(dialogZustand.eintrag), true); return false; }
    R().pin = R().pin.slice(0, -1);
  },
  abmelden() { dialogZu(); const r = R(); Z.raum[Z.geraet] = { ...raumGeraet(r.raum), gewaehlt: r.gewaehlt }; },
  waehlen(_, id) { R().gewaehlt = id; },
  aufnahmeStart(_, id) {
    if (!VORLAGEN[id]) { meldung("In der Vorschau sind Anna Muster (iPad, Raum 1) und Paul Probe (iMac, Raum 2) durchgespielt."); return false; }
    const r = R();
    termin(id).status = "aufnahme";
    r.gewaehlt = id;
    r.ansicht = "aufnahme";
    r.sekunden = 0;
    r.pausiert = false;
    aufnahmeStarten(Z.geraet);
  },
  pause() { R().pausiert = !R().pausiert; },
  beenden() {
    const r = R();
    termin(r.gewaehlt).status = "verarbeitung";
    r.ansicht = "verarbeitung";
    verarbeitungStarten(Z.geraet);
  },
  verwerfen() {
    const t = termin(R().gewaehlt);
    if (ich() !== t.behandler) { meldung(`Verwerfen darf nur ${person(t.behandler).name}.`); return false; }
    dialog(`<div class="dialog" role="alertdialog" aria-modal="true" aria-labelledby="vw-titel"><h2 id="vw-titel">Aufnahme verwerfen?</h2><p>Es entsteht kein Eintrag. Das lässt sich nicht rückgängig machen.</p>
      <div class="dialog-fuss"><button class="knopf" data-aktion="dialogZu">Abbrechen</button><button class="knopf stopp" data-aktion="verwerfenJa">Verwerfen und Audio löschen</button></div></div>`);
    return false;
  },
  verwerfenJa() {
    dialogZu();
    const r = R();
    stoppeUhren(Z.geraet);
    termin(r.gewaehlt).status = "geplant";
    r.ansicht = "tag";
    meldung("Verworfen. Es entsteht kein Eintrag.");
  },
  eintragOeffnen(_, id) { R().gewaehlt = id; R().ansicht = "eintrag"; },
  zurueckTag() { R().ansicht = "tag"; Z.anderer = null; },
  spaeterMac() { R().ansicht = "tag"; meldung("Der Eintrag wartet am Mac unter „Freigaben“."); },
};

function anmelden() {
  const r = R();
  r.user = r.person;
  r.pin = "";
  r.ansicht = "tag";
  if (Z.geraet === "imac") M().ansicht = "raum";
  render();
}

document.addEventListener("click", (ev) => {
  const el = ev.target.closest("[data-aktion]");
  if (!el || el.disabled) return;
  const fn = AKTIONEN[el.dataset.aktion];
  if (!fn) return;
  const ergebnis = fn(el.dataset.wert, el.dataset.id);
  if (ergebnis !== false) render();
});

document.addEventListener("submit", (ev) => {
  const form = ev.target.closest("[data-form]");
  if (!form) return;
  ev.preventDefault();
  const art = form.dataset.form;
  if (art === "anmelden") {
    anmelden();
  } else if (art === "freigabePin") {
    const e = eintrag(dialogZustand.eintrag);
    dialogZu();
    freigeben(e);
    render();
  } else if (art === "bearbeiten") {
    const d = dialogZustand;
    const e = eintrag(d.eintrag);
    const neu = form.elements.text.value.trim();
    if (neu && neu !== e.felder[d.feld].wert) { e.felder[d.feld].wert = neu; e.felder[d.feld].geaendert = true; meldung("Gespeichert."); }
    dialogZu();
    render();
  } else if (art === "anderer") {
    const z = form.elements.zahn.value.trim();
    if (!/^[1-4][1-8]$/.test(z)) { meldung("Bitte eine Zahnnummer nach FDI, z. B. 37."); return; }
    antwortGeben(eintrag(form.dataset.id), Number(form.dataset.wert), null, z);
    render();
  }
});

document.addEventListener("keydown", (ev) => {
  const dialogOffen = !document.getElementById("dialog").hidden;
  if (ev.key === "Escape" && dialogOffen) { dialogZu(); render(); return; }
  if (ev.key === "Enter" && ev.target.matches("tr[data-aktion]")) ev.target.click();
  // Ziffern am iPad-Code auch über die Tastatur
  const pinDialog = dialogZustand && dialogZustand.art === "pin";
  const ipadCode = Z.geraet === "ipad" && Z.raum.ipad.ansicht === "anmeldung" && !dialogOffen && Z.raum.ipad.person;
  if (pinDialog || ipadCode) {
    if (/^[0-9]$/.test(ev.key)) { if (AKTIONEN.ziffer(ev.key) !== false) render(); }
    if (ev.key === "Backspace") { if (AKTIONEN.loeschen() !== false) render(); }
  }
});
document.getElementById("dialog").addEventListener("click", (ev) => {
  if (ev.target.id === "dialog") { dialogZu(); render(); }
});

render();
ueberDialog();
