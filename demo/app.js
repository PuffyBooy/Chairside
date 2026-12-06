/* Chairside – klickbare Vorschau.
   Reines HTML/CSS/JS ohne Abhängigkeiten. Keine KI, kein Server, kein Mikrofon,
   keine Cookies, kein Speichern. Alle Namen, Nummern und Inhalte sind erfunden. */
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
  pause: '<path d="M9 5v14M15 5v14"/>',
  stopp: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
  person: '<circle cx="12" cy="8" r="4"/><path d="M4.5 20.5c.8-4 3.8-6 7.5-6s6.7 2 7.5 6"/>',
  schild: '<path d="M12 3l7.5 3v5.5c0 4.6-3.2 8.2-7.5 9.5-4.3-1.3-7.5-4.9-7.5-9.5V6z"/><path d="m9 12 2 2 4-4"/>',
  zahn: '<path d="M7.5 3.5c-2.8 0-4 2.3-4 4.8 0 3 1.4 4.3 1.9 7.2.4 2.6 1 5 2.4 5 1.6 0 1.6-5 4.2-5s2.6 5 4.2 5c1.4 0 2-2.4 2.4-5 .5-2.9 1.9-4.2 1.9-7.2 0-2.5-1.2-4.8-4-4.8-1.9 0-3 1.1-4.5 1.1S9.4 3.5 7.5 3.5z"/>',
  haken: '<path d="M5 12.5 9.5 17 19 7.5"/>',
};
const ico = (name, klasse = "ico") => `<svg class="${klasse}" viewBox="0 0 24 24" aria-hidden="true">${SYM[name]}</svg>`;
const esc = (s) => String(s).replace(/[&<>"]/g, (z) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[z]);

/* ---------- Erfundene Daten ---------- */
const DATUM = "Dienstag, 8. Dezember 2026";
const PRAXEN = {
  a: { name: "Ordination Dr. Beispiel", ort: "Musterdorf, Tirol", logo: "B", farben: ["#4E7D5B", "#3F6A4B", "#EEF4EF", "#DAE7DD"], farbname: "Salbei" },
  b: { name: "Zahnzentrum Musterstraße", ort: "Wien", logo: "ZM", farben: ["#3B63A6", "#2F5088", "#EDF2FA", "#D6E1F2"], farbname: "Blau" },
};
const PERSONEN = [
  { id: "eb", name: "Dr. Eva Beispiel", rolle: "Zahnärztin" },
  { id: "mm", name: "Dr. Max Muster", rolle: "Zahnarzt" },
  { id: "sv", name: "Sarah Vorlage", rolle: "Assistenz" },
  { id: "te", name: "Tom Exempel", rolle: "Assistenz" },
  { id: "lm", name: "Lisa Modell", rolle: "Prophylaxe" },
];
const initialen = (name) => name.replace("Dr. ", "").split(" ").map((w) => w[0]).join("");
const RAEUME = [
  { id: 1, name: "Raum 1", wer: "Dr. Eva Beispiel" },
  { id: 2, name: "Raum 2", wer: "Dr. Max Muster" },
  { id: 3, name: "Raum 3", wer: "Prophylaxe" },
];
const SLOTS = ["08:00", "08:30", "09:00", "09:30", "10:00", "10:30", "11:00", "11:30", "12:00", "12:30"];

function anfangsZustand() {
  return {
    geraet: "ipad",
    praxis: "a",
    termine: [
      { id: "t1", raum: 1, slot: 0, dauer: 1, name: "Josef Beispiel", was: "Kontrolle", status: "freigegeben" },
      { id: "t2", raum: 1, slot: 1, dauer: 1, name: "Maria Platzhalter", was: "Mundhygiene", status: "freigegeben" },
      { id: "t3", raum: 1, slot: 2, dauer: 1, name: "Lena Test", was: "Füllung", status: "eintrag" },
      { id: "t4", raum: 1, slot: 3, dauer: 1, name: "Anna Muster", was: "Kontrolle Füllung 36", status: "geplant", patient: true },
      { id: "t5", raum: 1, slot: 4, dauer: 2, name: "Franz Exempel", was: "Wurzelbehandlung", status: "geplant" },
      { id: "t6", raum: 1, slot: 6, dauer: 1, name: "Ines Normal", was: "Beratung", status: "geplant" },
      { id: "t7", raum: 2, slot: 1, dauer: 2, name: "Ben Kopie", was: "Krone Präparation", status: "freigegeben" },
      { id: "t8", raum: 2, slot: 3, dauer: 2, name: "Paul Probe", was: "Extraktion 48", status: "aufnahme" },
      { id: "t9", raum: 2, slot: 5, dauer: 2, name: "Karl Entwurf", was: "Implantat Beratung", status: "geplant" },
      { id: "t10", raum: 3, slot: 0, dauer: 2, name: "Tina Beispiel", was: "Prophylaxe", status: "freigegeben" },
      { id: "t11", raum: 3, slot: 5, dauer: 2, name: "Hanna Modell", was: "Prophylaxe", status: "einwilligung" },
      { id: "t12", raum: 3, slot: 8, dauer: 1, name: "Georg Vorlage", was: "Prophylaxe", status: "geplant" },
    ],
    eintraege: [
      {
        id: "e-lena", termin: "t3", name: "Lena Test", zeit: "09:00", raum: "Raum 1", dauer: "24 Min.",
        kopf: "08.12.2026, 09:00–09:24 · Raum 1 · Dr. Eva Beispiel", status: "offen",
        felder: [
          ["Anlass", "Kälteempfindlich oben rechts", "„Bei was Kaltem ziagt's oben rechts recht.“"],
          ["Befund", "16 O · Füllung mit Randspalt", "„Beim Sechser oben is a Spalt bei der Füllung.“"],
          ["Therapie", "16 O Kompositfüllung", "„Des mach ma glei neu, mit Komposit.“"],
          ["Aufklärung", "Mögliche Empfindlichkeit einige Tage", "„Kann sein, dass es a paar Tag empfindlich is.“"],
          ["Leistungen", "POS-0003 Füllung einflächig, 16", null, "nach Regel"],
          ["Folgetermin", "Bei Bedarf", "„Wenn's no weh tuat, meldn S' Ihna.“"],
        ],
        rueckfrage: {
          frage: "Hat die Patientin der Aufklärung zugestimmt?",
          zitat: "„Passt des so für Sie?“ – Antwort im Gespräch unverständlich",
          zeit: "14:05",
          antworten: [
            { text: "Ja, einverstanden", feld: "Aufklärung", anhang: ", einverstanden" },
            { text: "Nein", feld: "Aufklärung", anhang: ", nicht einverstanden" },
            { text: "Nicht dokumentieren", feld: null },
          ],
        },
        antwort: null,
      },
      {
        id: "e-otto", termin: null, name: "Otto Vorbild", zeit: "gestern", raum: "Raum 1", dauer: "31 Min.",
        kopf: "07.12.2026, 15:00–15:31 · Raum 1 · Dr. Eva Beispiel", status: "offen",
        felder: [
          ["Anlass", "Halbjährliche Kontrolle", "„I bin zur Kontrolle do.“"],
          ["Befund", "Keine Auffälligkeiten erwähnt", "„Schaut alles guat aus.“"],
          ["Therapie", "Keine", null],
          ["Aufklärung", "Keine", null],
          ["Leistungen", "POS-0004 Kontrolle", null, "nach Regel"],
          ["Folgetermin", "Kontrolle in 6 Monaten", "„In an halben Jahr sehn ma uns wieder.“"],
        ],
        rueckfrage: null, antwort: null,
      },
    ],
    heuteFreigegeben: 5,
    ipad: { angemeldet: null, person: null, pin: "", ansicht: "anmeldung", gewaehlt: "t4", sekunden: 0, pausiert: false, schritt: 0, nurLesen: false },
    mac: { ansicht: "kalender", eintrag: "e-lena", filter: "offen" },
  };
}

function annaEintrag() {
  return {
    id: "e-anna", termin: "t4", name: "Anna Muster", zeit: "09:30", raum: "Raum 1", dauer: "28 Min.",
    kopf: "08.12.2026, 09:30–09:58 · Raum 1 · Dr. Eva Beispiel", status: "offen",
    felder: [
      ["Anlass", "Schmerzen beim Kauen unten links seit etwa einer Woche", "„Seit a Wochn tuat's unten links beim Beißen weh.“"],
      ["Befund", "36 MO · Füllung undicht", "„Die Füllung am Sechser is undicht.“"],
      ["Therapie", "36 MO Kompositfüllung · Leitungsanästhesie", "„Mach ma neu, mit Komposit. A Spritzerl kriegen S' vorher.“"],
      ["Aufklärung", "Mögliche Empfindlichkeit einige Tage, einverstanden", "„Kann sein, dass er a paar Tag empfindlich is.“ – „Passt.“"],
      ["Leistungen", "POS-0000 Füllung zweiflächig, 36 · POS-0001 Leitungsanästhesie", null, "nach Regel"],
      ["Folgetermin", "Kontrolle in 2 Wochen", "„Kommen S' in zwa Wochn nomal.“"],
    ],
    rueckfrage: {
      frage: "Welcher Zahn ist „der dahinter“ gemeint?",
      zitat: "„…und der dahinter schaut a nit guat aus.“",
      zeit: "03:12",
      antworten: [
        { text: "37", feld: "Befund", anhang: "; 37 · auffällig laut Gespräch, nicht näher beschrieben", zahn: "37" },
        { text: "38", feld: "Befund", anhang: "; 38 · auffällig laut Gespräch, nicht näher beschrieben", zahn: "38" },
        { text: "Anderer Zahn", anderer: true },
        { text: "Nicht dokumentieren", feld: null },
      ],
    },
    antwort: null,
  };
}

let Z = anfangsZustand();
let uhr = null;
let pegelUhr = null;
let schrittUhr = null;

/* ---------- Ableitungen ---------- */
const termin = (id) => Z.termine.find((t) => t.id === id);
const eintrag = (id) => Z.eintraege.find((e) => e.id === id);
const eintragZuTermin = (tid) => Z.eintraege.find((e) => e.termin === tid);
const rueckfrageOffen = (e) => !!(e && e.rueckfrage && !e.antwort && e.status !== "freigegeben");

function status(t) {
  if (t.status === "eintrag" || t.status === "fertig") {
    const e = eintragZuTermin(t.id);
    if (!e) return "geplant";
    if (e.status === "freigegeben") return "freigegeben";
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
const offeneEintraege = () => Z.eintraege.filter((e) => e.status !== "freigegeben");
const praxis = () => PRAXEN[Z.praxis];
const zeit = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

/* ---------- Mac „Klar“ ---------- */
const NAV = [
  ["Praxisalltag", [["uebersicht", "Übersicht", "haus"], ["kalender", "Kalender", "kalender"], ["patienten", "Patient:innen", "personen"], ["freigaben", "Freigaben", "freigabe"]]],
  ["Dokumentation", [["eintraege", "Einträge", "eintraege"], ["leistungen", "Leistungen", "leistungen"], ["lernen", "Lernen", "lernen"]]],
  ["System", [["raeume", "Räume & Mikros", "mikro"], ["einstellungen", "Einstellungen", "einstellungen"]]],
];

function macSeitenleiste() {
  const p = praxis();
  const aktiv = Z.mac.ansicht === "akte" ? "patienten" : Z.mac.ansicht;
  let html = `<nav class="seitenleiste" aria-label="Navigation">
    <div class="ampel" aria-hidden="true"><i></i><i></i><i></i></div>
    <button class="praxis-wahl" data-aktion="mac" data-wert="einstellungen" title="Praxis wechseln">
      <span class="praxis-logo">${esc(p.logo)}</span>
      <span class="praxis-text"><b>${esc(p.name)}</b><span>${esc(p.ort)}</span></span>
      ${ico("runter")}
    </button>`;
  for (const [gruppe, eintraege] of NAV) {
    html += `<div class="nav-gruppe">${gruppe}</div>`;
    for (const [id, text, sym] of eintraege) {
      const zaehler = id === "freigaben" && offeneEintraege().length ? `<span class="zaehler">${offeneEintraege().length}</span>` : "";
      html += `<button class="nav-eintrag ${aktiv === id ? "aktiv" : ""}" data-aktion="mac" data-wert="${id}" ${aktiv === id ? 'aria-current="page"' : ""}>${ico(sym)}${text}${zaehler}</button>`;
    }
  }
  html += `<div class="person-unten"><span class="avatar">EB</span><div><b>Dr. Eva Beispiel</b><span>Zahnärztin</span></div></div></nav>`;
  return html;
}

function brotkrumen(teile, rechts = "") {
  const krumen = teile
    .map((t, i) => (i === teile.length - 1 ? `<span class="hier">${esc(t[0])}</span>` : `<button data-aktion="mac" data-wert="${t[1]}">${esc(t[0])}</button>`))
    .join("<span>/</span>");
  return `<div class="kopf"><div class="brotkrumen"><button data-aktion="mac" data-wert="uebersicht" aria-label="Übersicht">${ico("haus")}</button><span>/</span>${krumen}</div>${rechts}</div>`;
}
const titel = (sym, h1, unter) => `<div class="titel"><div class="titel-kachel">${ico(sym)}</div><div><h1>${h1}</h1><p>${unter}</p></div></div>`;

function kennzahlen() {
  const heute = Z.termine;
  const erledigt = heute.filter((t) => status(t) === "freigegeben").length;
  const laufend = heute.filter((t) => status(t) === "aufnahme");
  const offen = offeneEintraege();
  const mitRf = offen.filter(rueckfrageOffen).length;
  const einw = heute.filter((t) => status(t) === "einwilligung");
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
  html += `<div class="kalender"><div class="kal-kopf"><span></span>${RAEUME.map((r) => `<span><b>${r.name}</b> · ${r.wer}</span>`).join("")}</div><div class="kal-raster">`;
  SLOTS.forEach((s, i) => {
    html += `<div class="kal-zeit zahl" style="grid-row:${i + 1};grid-column:1">${s}</div>`;
    for (let r = 0; r < 3; r++) html += `<div class="kal-zelle" style="grid-row:${i + 1};grid-column:${r + 2}"></div>`;
  });
  for (const t of Z.termine) {
    const s = status(t);
    html += `<button class="termin ${s === "aufnahme" ? "laeuft" : ""}" style="grid-row:${t.slot + 1} / span ${t.dauer};grid-column:${t.raum + 1}" data-aktion="termin" data-id="${t.id}">
      <span class="termin-zeile"><b>${esc(t.name)}</b>${statusBadge(t)}</span>${t.dauer > 1 ? `<small>${esc(t.was)}</small>` : ""}</button>`;
  }
  // Jetzt-Linie bei 09:40
  html += `<div class="jetzt-linie" style="top:${(3 + 10 / 30) * 42}px" aria-hidden="true"></div></div></div>`;
  return html;
}

function feldZeilen(e) {
  return e.felder
    .map(([label, wert, zitat, zusatz]) => `<div class="feld"><span>${label}</span><span>${esc(wert)}${zusatz ? badge("neutral", zusatz) : ""}${zitat ? `<span class="zitat">${esc(zitat)}</span>` : ""}</span></div>`)
    .join("");
}

function rueckfrageBlock(e) {
  if (!e.rueckfrage) return "";
  if (e.antwort) {
    return `<div class="beantwortet">${ico("haken")}Rückfrage beantwortet: ${esc(e.antwort)}</div>`;
  }
  const r = e.rueckfrage;
  return `<div class="rueckfrage" role="group" aria-label="Rückfrage">
    <div class="rueckfrage-frage">${ico("hinweis")}Rückfrage: ${esc(r.frage)}</div>
    <div class="rueckfrage-zitat">${esc(r.zitat)} · bei ${r.zeit}</div>
    <div class="rueckfrage-antworten">${r.antworten.map((a, i) => `<button data-aktion="antwort" data-id="${e.id}" data-wert="${i}">${esc(a.text)}</button>`).join("")}</div>
  </div>`;
}

function macFreigaben() {
  const offen = offeneEintraege();
  const filter = Z.mac.filter;
  let liste;
  if (filter === "rueckfrage") liste = offen.filter(rueckfrageOffen);
  else if (filter === "freigegeben") liste = Z.eintraege.filter((e) => e.status === "freigegeben");
  else liste = offen;
  if (!liste.find((e) => e.id === Z.mac.eintrag)) Z.mac.eintrag = liste[0] ? liste[0].id : null;
  const e = Z.mac.eintrag ? eintrag(Z.mac.eintrag) : null;

  let html = brotkrumen(e ? [["Freigaben", "freigaben"], [e.name]] : [["Freigaben"]], `<div class="suche">${ico("suche")}Suchen …</div><button class="knopf nur-ico" data-aktion="nicht" aria-label="Filter">${ico("filter")}</button>`);
  html += titel("freigabe", "Freigaben", "Nur Ärzt:innen können freigeben. Danach geht der Eintrag in die Ordinationssoftware.");
  const chip = (id, text, n) => `<button class="chip ${filter === id ? "aktiv" : ""}" data-aktion="filter" data-wert="${id}">${text} <span class="n zahl">${n}</span></button>`;
  html += `<div class="werkzeuge">${chip("offen", "Offen", offen.length)}${chip("rueckfrage", "Mit Rückfrage", offen.filter(rueckfrageOffen).length)}${chip("freigegeben", "Heute freigegeben", Z.heuteFreigegeben + Z.eintraege.filter((x) => x.status === "freigegeben").length)}</div>`;
  html += `<div class="freigabe-raster"><div class="liste-karten">`;
  if (!liste.length) html += `<div class="leer">${filter === "freigegeben" ? "In der Vorschau wurde heute noch nichts freigegeben." : "Nichts offen. Alles freigegeben."}</div>`;
  for (const x of liste) {
    const b = x.status === "freigegeben" ? badge("ok", "Freigegeben") : rueckfrageOffen(x) ? badge("offen", "1 Rückfrage") : badge("neutral", "Bereit");
    html += `<button class="liste-karte ${x.id === Z.mac.eintrag ? "aktiv" : ""}" data-aktion="eintrag" data-id="${x.id}"><b>${esc(x.name)}</b><span class="zeit zahl">${x.zeit}</span><small>${x.raum} · ${x.dauer}</small>${b}</button>`;
  }
  html += `</div>`;
  if (e) {
    const gesperrt = rueckfrageOffen(e);
    const fertig = e.status === "freigegeben";
    html += `<section class="eintrag-panel" aria-label="Eintrag">
      <div class="eintrag-kopf"><div><h2>${esc(e.name)}</h2><p>${esc(e.kopf)}</p></div><button class="knopf" data-aktion="anhoeren">${ico("abspielen")}Gespräch anhören</button></div>
      <div class="eintrag-koerper">${rueckfrageBlock(e)}<div style="margin-top:10px">${feldZeilen(e)}</div></div>
      <div class="eintrag-fuss">
        <p>${fertig ? "Freigegeben. Im echten System ist der Eintrag jetzt in der Ordinationssoftware." : gesperrt ? "Freigabe möglich, sobald die Rückfrage beantwortet ist." : "Alles geprüft? Dann freigeben."}</p>
        <button class="knopf" data-aktion="nicht">Bearbeiten</button>
        <button class="knopf primaer" data-aktion="freigeben" data-id="${e.id}" ${gesperrt || fertig ? "disabled" : ""}>${ico("finger")}${fertig ? "Freigegeben" : "Mit Touch ID freigeben"}</button>
      </div></section>`;
  } else {
    html += `<div class="leer" style="align-self:start">Kein Eintrag ausgewählt.</div>`;
  }
  html += `</div>`;
  return html;
}

function macPatienten() {
  let html = brotkrumen([["Patient:innen"]], `<div class="suche">${ico("suche")}Name oder Nummer …</div><button class="knopf primaer" data-aktion="nicht">${ico("plus")}Neue Patient:in</button>`);
  html += titel("personen", "Patient:innen", "Stammdaten kommen aus der Ordinationssoftware. Chairside führt Einwilligungen und Einträge.");
  const zeilen = [
    ["Anna Muster", "Privat", "heute, 09:30", "ok", "Erteilt", true],
    ["Lena Test", "Privat", "heute, 09:00", "ok", "Erteilt"],
    ["Franz Exempel", "Kasse", "heute, 10:00", "ok", "Erteilt"],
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
  const gewaehlterZahn = e && e.antwortZahn;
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
    <div class="kachel breit2"><div class="kachel-titel">${ico("zahn")}Zahnschema (FDI)<span class="legende">${badge("ok", "Füllung")}${badge("info", "Krone")}${badge("offen", "Rückfrage")}</span></div>${zahnschema(rf, gewaehlterZahn)}</div>
    <div class="kachel"><div class="kachel-titel">${ico("leistungen")}Leistungen 2026</div>
      <div class="leistung"><span>POS-0000 Füllung zweiflächig</span><span class="zahl">36</span></div>
      <div class="leistung"><span>POS-0001 Leitungsanästhesie</span><span class="zahl">36</span></div>
      <div class="leistung"><span>POS-0002 Krone</span><span class="zahl">46</span></div></div>
    <div class="kachel breit3"><div class="kachel-titel">${ico("eintraege")}Einträge</div>
      <table class="tabelle"><thead><tr><th>Datum</th><th>Anlass</th><th>Befund</th><th>Ärztin</th><th>Status</th></tr></thead><tbody>`;
  if (e) {
    const b = e.status === "freigegeben" ? badge("ok", "Freigegeben") : rf ? badge("offen", "1 Rückfrage") : badge("offen", "Wartet auf Freigabe");
    html += `<tr class="klickbar" data-aktion="eintrag" data-id="${e.id}" tabindex="0"><td class="zahl">08.12.2026</td><td>Kontrolle Füllung 36</td><td>${esc(e.felder[1][1])}</td><td>Dr. Eva Beispiel</td><td>${b}</td></tr>`;
  } else if (status(t4) === "aufnahme" || status(t4) === "verarbeitung") {
    html += `<tr><td class="zahl">08.12.2026</td><td>Kontrolle Füllung 36</td><td>–</td><td>Dr. Eva Beispiel</td><td>${statusBadge(t4)}</td></tr>`;
  }
  html += `<tr><td class="zahl">12.11.2026</td><td>Schmerzen unten links</td><td>36 MO Karies</td><td>Dr. Eva Beispiel</td><td>${badge("ok", "Freigegeben")}</td></tr>
      </tbody></table></div></div>`;
  return html;
}

function zahnschema(rueckfrage, gewaehlt) {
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
  html += titel("haus", "Übersicht", `${DATUM} · Guten Morgen, Dr. Eva Beispiel`);
  html += kennzahlen();
  html += `<div class="kachel"><div class="kachel-titel">${ico("hinweis")}Braucht eine Handlung</div><table class="tabelle"><thead><tr><th>Was</th><th>Wer</th><th>Wo</th><th>Status</th></tr></thead><tbody>`;
  for (const e of offeneEintraege()) {
    html += `<tr class="klickbar" data-aktion="eintrag" data-id="${e.id}" tabindex="0"><td>Eintrag freigeben</td><td><b>${esc(e.name)}</b></td><td>${e.raum}</td><td>${rueckfrageOffen(e) ? badge("offen", "Rückfrage") : badge("neutral", "Bereit")}</td></tr>`;
  }
  for (const t of Z.termine.filter((x) => status(x) === "einwilligung")) {
    html += `<tr class="klickbar" data-aktion="nicht" tabindex="0"><td>Einwilligung erfassen</td><td><b>${esc(t.name)}</b></td><td>Raum ${t.raum}, ${SLOTS[t.slot]}</td><td>${badge("offen", "Einwilligung fehlt")}</td></tr>`;
  }
  html += `</tbody></table></div>`;
  return html;
}

const PLATZHALTER = {
  eintraege: ["eintraege", "Einträge", "Alle freigegebenen Einträge, durchsuchbar und exportierbar."],
  leistungen: ["leistungen", "Leistungen", "Vorgeschlagene Leistungen nach festen Regeln, zur Übergabe an die Ordinationssoftware. Die Abrechnung selbst bleibt dort."],
  lernen: ["lernen", "Lernen", "Wiederkehrende Korrekturen werden nur mit Zustimmung zu Textbausteinen, die das System künftig berücksichtigt."],
  raeume: ["mikro", "Räume & Mikros", "Räume, Raumgeräte und Mikrofone verwalten und testen."],
};

function macPlatzhalter(id) {
  const [sym, h, text] = PLATZHALTER[id];
  return brotkrumen([[h]]) + titel(sym, h, esc(text)) + `<div class="platzhalter-seite"><h2>In der Vorschau nicht ausgebaut</h2><p>Probier stattdessen Kalender, Patient:innen oder Freigaben.</p></div>`;
}

function macEinstellungen() {
  let html = brotkrumen([["Einstellungen"]]);
  html += titel("einstellungen", "Einstellungen", "Darstellung pro Ordination: Logo, Name und eine Akzentfarbe. Statusfarben bleiben überall gleich.");
  html += `<div class="theming">`;
  for (const [id, p] of Object.entries(PRAXEN)) {
    html += `<button class="theming-karte ${Z.praxis === id ? "aktiv" : ""}" data-aktion="praxis" data-wert="${id}" style="--akzent:${p.farben[0]}">
      <span class="praxis-logo">${esc(p.logo)}</span><span><b>${esc(p.name)}</b><span>${esc(p.ort)} · Akzent ${p.farbname} ${p.farben[0]}</span></span></button>`;
  }
  html += `</div><p style="color:var(--text-gedaempft);font-size:14px;margin-top:16px;max-width:760px">Beide Praxen sind erfunden. Die Farbe gilt auch am iPad: wechsle oben auf „iPad“, um es zu sehen.</p>`;
  return html;
}

function renderMac() {
  const a = Z.mac.ansicht;
  const inhalt =
    a === "kalender" ? macKalender() :
    a === "freigaben" ? macFreigaben() :
    a === "patienten" ? macPatienten() :
    a === "akte" ? macAkte() :
    a === "uebersicht" ? macUebersicht() :
    a === "einstellungen" ? macEinstellungen() :
    macPlatzhalter(a);
  return `<div class="mac-app">${macSeitenleiste()}<main class="inhalt">${inhalt}</main></div>`;
}

/* ---------- iPad „Apple-Standard“ ---------- */
function ipadAnmeldung() {
  const p = praxis();
  const person = PERSONEN.find((x) => x.id === Z.ipad.person);
  return `<div class="anmeldung">
    <div class="ipad-praxis"><span class="praxis-logo">${esc(p.logo)}</span>${esc(p.name)}</div>
    <div class="personen">${PERSONEN.map((x) => `<button class="person ${x.id === Z.ipad.person ? "aktiv" : ""}" data-aktion="person" data-wert="${x.id}" aria-pressed="${x.id === Z.ipad.person}"><span class="rund">${initialen(x.name)}</span>${esc(x.name)}</button>`).join("")}</div>
    <div class="pin-text">${person ? `Code für ${esc(person.name)} eingeben` : "Wer bist du? Tippe auf deinen Namen."}</div>
    <div class="punkte" id="punkte" aria-label="${Z.ipad.pin.length} von 4 Ziffern">${[0, 1, 2, 3].map((i) => `<i class="${i < Z.ipad.pin.length ? "voll" : ""}"></i>`).join("")}</div>
    <div class="tasten">${[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `<button class="taste" data-aktion="ziffer" data-wert="${n}" ${person ? "" : "disabled"}>${n}</button>`).join("")}
      <span></span><button class="taste" data-aktion="ziffer" data-wert="0" ${person ? "" : "disabled"}>0</button><button class="taste-text" data-aktion="loeschen">Löschen</button></div>
  </div>`;
}

function naechsterTermin() {
  return Z.termine.find((t) => t.raum === 1 && status(t) === "geplant");
}

function ipadTag() {
  const p = praxis();
  const raum1 = Z.termine.filter((t) => t.raum === 1);
  const naechster = naechsterTermin();
  const ich = PERSONEN.find((x) => x.id === Z.ipad.angemeldet);
  const zeile = (t) => {
    const s = status(t);
    const rechts = t === naechster && t.id !== Z.ipad.gewaehlt ? badge("info", "Als Nächstes") : t.id === Z.ipad.gewaehlt ? (t === naechster ? '<span class="naechste">Nächste</span>' : s !== "geplant" ? statusBadge(t, true) : "") : s !== "geplant" ? statusBadge(t, true) : "";
    return `<button class="gruppe-zeile ${t.id === Z.ipad.gewaehlt ? "gewaehlt" : ""}" data-aktion="waehlen" data-id="${t.id}"><span class="zeit zahl">${SLOTS[t.slot]}</span><span><b>${esc(t.name)}</b><small>${esc(t.was)}</small></span>${rechts}</button>`;
  };
  // Gruppen wie in Apples Listen: vor dem gewählten Termin, der gewählte, danach
  const idx = raum1.findIndex((t) => t.id === Z.ipad.gewaehlt);
  const davor = raum1.slice(0, idx), danach = raum1.slice(idx + 1), gew = raum1[idx];
  let links = `<div class="ipad-praxis"><span class="praxis-logo">${esc(p.logo)}</span>${esc(p.name)}<button class="ipad-avatar" data-aktion="abmelden" title="Abmelden (${esc(ich.name)})" aria-label="Abmelden">${initialen(ich.name)}</button></div>
    <div class="ipad-gross">Heute</div><div class="ipad-unter">${DATUM.replace(" 2026", "")} · Raum 1</div>`;
  if (davor.length) links += `<div class="gruppe">${davor.map(zeile).join("")}</div>`;
  links += `<div class="gruppe" style="background:transparent">${zeile(gew)}</div>`;
  if (danach.length) links += `<div class="gruppe">${danach.map(zeile).join("")}</div>`;

  const t = gew;
  const s = status(t);
  const kontext = t === naechster ? `${SLOTS[t.slot]} · Als Nächstes` : `${SLOTS[t.slot]} · ${STATUS[s][1] === "Wartet auf Freigabe" ? "In Freigabe" : STATUS[s][1]}`;
  let haupt, neben;
  if (s === "geplant") {
    haupt = `<button class="ipad-haupt" data-aktion="aufnahmeStart" data-id="${t.id}">${ico("mikro")}Aufnahme starten</button>`;
    neben = `<button class="ipad-neben" data-aktion="ohneAufnahme">Ohne Aufnahme behandeln</button>`;
  } else if (s === "rueckfrage" || s === "freigabe") {
    haupt = `<button class="ipad-haupt" data-aktion="eintragIpad" data-id="${t.id}">${ico("freigabe")}Eintrag prüfen</button>`;
    neben = `<button class="ipad-neben" data-aktion="geraet" data-wert="mac">Lieber später am Mac</button>`;
  } else {
    haupt = `<button class="ipad-haupt" data-aktion="eintragIpad" data-id="${t.id}">${ico("eintraege")}Eintrag ansehen</button>`;
    neben = "";
  }
  const besuch = t.patient ? "12.11. · Füllung 36" : "–";
  const rechts = `<div class="ipad-kontext">${kontext}</div><div class="ipad-name">${esc(t.name)}</div>
    <div class="info-gruppe">
      <div class="z"><span>Behandlung</span><span>${esc(t.was)}</span></div>
      <div class="z"><span>Einwilligung</span><span>${badge("ok", "Aufnahme erlaubt")}</span></div>
      <div class="z"><span>Letzter Besuch</span><span>${besuch}</span></div>
    </div>
    <div class="ipad-fuss">${haupt}${neben}</div>`;
  return `<div class="ipad-geteilt"><aside class="ipad-links">${links}</aside><section class="ipad-rechts">${rechts}</section></div>`;
}

function ipadAufnahme() {
  const t = termin(Z.ipad.gewaehlt);
  const pausiert = Z.ipad.pausiert;
  return `<div class="ipad-voll">
    <div class="aufnahme-kopf"><span>Raum 1 · Dr. Eva Beispiel</span>${pausiert ? badge("neutral", "Pausiert") : badge("aufnahme", "Aufnahme läuft (simuliert)")}</div>
    <div class="aufnahme-name">${esc(t.name)}</div><div class="aufnahme-was">${esc(t.was)}</div>
    <div class="aufnahme-zeit" id="aufnahme-zeit">${zeit(Z.ipad.sekunden)}</div>
    <div class="pegel ${pausiert ? "pause" : ""}" id="pegel" aria-hidden="true">${Array.from({ length: 48 }, () => '<i style="height:6px"></i>').join("")}</div>
    <div class="mikros">
      <div class="z">${ico("mikro")}Mikro Ärztin${badge("ok", "Gut")}</div>
      <div class="z">${ico("mikro")}Mikro Patientin${badge("ok", "Gut")}</div>
    </div>
    <div class="aufnahme-knoepfe">
      <button class="knopf-pause" data-aktion="pause">${ico(pausiert ? "abspielen" : "pause")}${pausiert ? "Weiter" : "Pause"}</button>
      <button class="knopf-stopp" data-aktion="beenden">${ico("stopp")}Beenden</button>
    </div>
  </div>`;
}

const SCHRITTE = ["Aufnahme gesichert", "Gesprochenes erkannt", "Sprecher:innen getrennt", "Eintrag nach festem Schema erstellt", "Leistungen nach Regeln vorgeschlagen"];
function ipadVerarbeitung() {
  const t = termin(Z.ipad.gewaehlt);
  return `<div class="ipad-voll"><div class="verarbeitung">
    <h2>Eintrag für ${esc(t.name)} wird erstellt</h2>
    <p>Im echten System passiert das lokal am Praxisserver. Hier ist es nur nachgestellt.</p>
    <div class="gruppe" style="background:var(--ipad-hintergrund)">${SCHRITTE.map((s, i) => `<div class="schritt">${s}<span class="status">${i < Z.ipad.schritt ? badge("ok", "Fertig") : i === Z.ipad.schritt ? '<span class="kreisel" aria-label="läuft"></span>' : ""}</span></div>`).join("")}</div>
  </div></div>`;
}

function ipadEintrag() {
  const t = termin(Z.ipad.gewaehlt);
  const e = eintragZuTermin(t.id);
  if (!e) return ipadTag();
  const rf = rueckfrageOffen(e);
  const fertig = e.status === "freigegeben";
  const felder = e.felder.map(([l, w, z, zusatz]) => `<div class="z"><small>${l}</small>${esc(w)}${zusatz ? " " + badge("neutral", zusatz) : ""}${z ? `<span class="zitat">${esc(z)}</span>` : ""}</div>`).join("");
  return `<div class="ipad-eintrag">
    <div class="ipad-navleiste"><button data-aktion="zurueckTag">${ico("links")}Heute</button><span class="mitte">Eintrag</span><span class="platz"></span></div>
    <div class="ipad-eintrag-koerper">
      <div class="ipad-name">${esc(t.name)}</div>
      <div class="ipad-unter">${esc(t.was)} · ${e.dauer} · Raum 1 ${fertig ? " · " + badge("ok", "Freigegeben") : ""}</div>
      ${rueckfrageBlock(e)}
      <div class="gruppe ipad-felder">${felder}</div>
    </div>
    ${fertig ? "" : `<div class="ipad-eintrag-fuss">
      <button class="ipad-haupt" data-aktion="freigeben" data-id="${e.id}" ${rf ? "disabled" : ""}>${ico("finger")}${rf ? "Erst Rückfrage beantworten" : "Mit Face ID freigeben"}</button>
      <button class="ipad-neben" data-aktion="spaeterMac">Später am Mac</button>
    </div>`}
  </div>`;
}

function renderIpad() {
  const a = Z.ipad.ansicht;
  if (a === "anmeldung") return ipadAnmeldung();
  if (a === "aufnahme") return ipadAufnahme();
  if (a === "verarbeitung") return ipadVerarbeitung();
  if (a === "eintrag") return ipadEintrag();
  return ipadTag();
}

/* ---------- Tipps ---------- */
function tippText() {
  if (Z.geraet === "ipad") {
    const a = Z.ipad.ansicht;
    if (a === "anmeldung") return Z.ipad.person ? "Jeder vierstellige Code passt. In echt meldet man sich am iPad mit Code oder Face ID an." : "Das iPad hängt im Behandlungsraum. <strong>Tippe auf eine Person</strong>, um dich anzumelden.";
    if (a === "aufnahme") return "Es wird <strong>nichts</strong> aufgenommen, der Pegel ist nur Animation. Tippe auf <strong>Beenden</strong>, wenn die Behandlung „fertig“ ist.";
    if (a === "verarbeitung") return "Aus dem Gespräch wird ein strukturierter Eintrag. Das System schlägt keine Behandlung vor, es schreibt nur auf, was gesagt wurde.";
    if (a === "eintrag") {
      const e = eintragZuTermin(Z.ipad.gewaehlt);
      if (rueckfrageOffen(e)) return "Unklare Stellen werden <strong>nicht geraten</strong>: Das System fragt nach und zeigt das wörtliche Zitat. Beantworte die Rückfrage.";
      if (e && e.status === "freigegeben") return "Fertig. Schau dir am <strong>Mac</strong> an, wie der Tag in der Zentrale aussieht.";
      return "Jetzt freigeben, oder den Eintrag später in Ruhe am Mac prüfen.";
    }
    const s = status(termin(Z.ipad.gewaehlt));
    if (s === "geplant" && termin(Z.ipad.gewaehlt) === naechsterTermin() && Z.ipad.gewaehlt === "t4") return "Anna Muster ist als Nächste dran. <strong>Starte die Aufnahme</strong>, das Mikrofon deines Geräts wird nicht benutzt.";
    if (s === "freigegeben") return "Der Durchlauf ist fertig. Wechsle oben auf <strong>Mac · Zentrale</strong> oder starte neu.";
    return "Tippe links auf einen Termin. Durchgespielt ist der Termin von <strong>Anna Muster</strong> um 09:30.";
  }
  const a = Z.mac.ansicht;
  if (a === "kalender") return "Der Mac ist die Zentrale: Räume als Spalten, Status pro Termin. <strong>Klick auf einen Termin</strong> oder auf „Warten auf Freigabe“.";
  if (a === "freigaben") {
    const e = Z.mac.eintrag && eintrag(Z.mac.eintrag);
    if (e && rueckfrageOffen(e)) return "Jedes Feld zeigt sein Zitat aus dem Gespräch. Die Freigabe bleibt gesperrt, bis die <strong>Rückfrage</strong> beantwortet ist.";
    return "Freigeben heißt: Die Ärztin bestätigt den Eintrag, erst dann geht er weiter. Touch ID ist hier nur nachgestellt.";
  }
  if (a === "akte") return "Die Akte als Kacheln: Stammdaten, Einwilligung, Termine, Zahnschema, Leistungen, Einträge. Alle Angaben sind erfunden.";
  if (a === "einstellungen") return "Jede Ordination bekommt ihr Logo und eine Akzentfarbe. <strong>Wähle die zweite Praxis</strong>, um das Theming zu sehen.";
  return "Durchgespielt sind Kalender, Patient:innen (Anna Muster), Freigaben und Einstellungen.";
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

function render() {
  farbenSetzen();
  geraetEl.className = "geraet " + Z.geraet;
  geraetEl.setAttribute("aria-label", Z.geraet === "ipad" ? "iPad im Behandlungsraum (Vorschau)" : "Mac in der Zentrale (Vorschau)");
  geraetEl.innerHTML = `<div class="bildschirm">${Z.geraet === "ipad" ? renderIpad() : renderMac()}</div>`;
  for (const id of ["ipad", "mac"]) document.getElementById("tab-" + id).setAttribute("aria-selected", String(Z.geraet === id));
  tippEl.innerHTML = `<span class="tipp-marke">Tipp</span><span>${tippText()}</span>`;
  skalieren();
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

function dialog(html) {
  const el = document.getElementById("dialog");
  el.innerHTML = html;
  el.hidden = false;
  const knopf = el.querySelector("button");
  if (knopf) knopf.focus();
}
function dialogZu() {
  document.getElementById("dialog").hidden = true;
}

function ueberDialog() {
  dialog(`<div class="dialog" role="dialog" aria-modal="true" aria-labelledby="ueber-titel">
    <h2 id="ueber-titel">Chairside – klickbare Vorschau</h2>
    <p>Chairside soll Zahnarztpraxen die Dokumentation abnehmen: Das Behandlungsgespräch wird lokal in der Praxis aufgezeichnet, daraus entsteht ein strukturierter Karteieintrag, die Ärztin prüft und gibt frei. Unklares wird nicht geraten, sondern als Rückfrage mit Zitat gezeigt.</p>
    <p><strong>Diese Seite ist nur eine Vorschau</strong>, kein Produkt. Das echte Chairside entsteht als native App für iPad und Mac und läuft komplett in der Praxis.</p>
    <ul>
      <li>Alle Namen, Daten, Zitate und Positionsnummern sind <strong>erfunden</strong>. Ähnlichkeiten mit echten Personen sind zufällig.</li>
      <li>Es wird <strong>nichts aufgenommen</strong>, keine KI läuft, nichts wird gespeichert oder gesendet. Keine Cookies, keine Tracker, keine externen Schriften.</li>
      <li>Kein Medizinprodukt, nicht für den Einsatz mit echten Patientendaten.</li>
    </ul>
    <p style="font-size:13.5px;color:#66706A">© 2026 PuffyBooy. Alle Rechte vorbehalten. <a href="https://github.com/PuffyBooy/Chairside" rel="noopener">Quelltext auf GitHub</a>.</p>
    <div class="dialog-fuss"><button class="knopf primaer" data-aktion="dialogZu">Vorschau ansehen</button></div>
  </div>`);
}

function biometrie(art, beiOk) {
  const ipad = art === "face";
  dialog(`<div class="dialog touch" role="dialog" aria-modal="true" aria-labelledby="bio-titel" id="bio">
    ${ico("finger", "ico fingerabdruck")}
    <h2 id="bio-titel">${ipad ? "Face ID" : "Touch ID"}</h2>
    <p>Dr. Eva Beispiel gibt den Eintrag frei.<br><small style="color:#66706A">In der Vorschau nur nachgestellt.</small></p>
    <div class="dialog-fuss" style="justify-content:center">
      <button class="knopf" data-aktion="dialogZu">Abbrechen</button>
      <button class="knopf primaer" data-aktion="bioOk">${ipad ? "Ansehen (simuliert)" : "Finger auflegen (simuliert)"}</button>
    </div></div>`);
  bioWeiter = beiOk;
}
let bioWeiter = null;

/* ---------- Aufnahme-Simulation ---------- */
function aufnahmeStarten() {
  stoppeUhren();
  uhr = setInterval(() => {
    if (Z.ipad.pausiert) return;
    Z.ipad.sekunden += 1;
    const el = document.getElementById("aufnahme-zeit");
    if (el) el.textContent = zeit(Z.ipad.sekunden);
  }, 1000);
  pegelUhr = setInterval(() => {
    const el = document.getElementById("pegel");
    if (!el || Z.ipad.pausiert) return;
    const t = Date.now() / 260;
    el.querySelectorAll("i").forEach((b, i) => {
      const h = 8 + Math.abs(Math.sin(t + i * 0.55) * Math.cos(t * 0.7 + i * 0.21)) * 56 + Math.random() * 6;
      b.style.height = `${h.toFixed(0)}px`;
    });
  }, 120);
}
function stoppeUhren() {
  clearInterval(uhr);
  clearInterval(pegelUhr);
  clearInterval(schrittUhr);
}

function verarbeitungStarten() {
  stoppeUhren();
  Z.ipad.schritt = 0;
  schrittUhr = setInterval(() => {
    Z.ipad.schritt += 1;
    if (Z.ipad.schritt > SCHRITTE.length) {
      clearInterval(schrittUhr);
      const t = termin("t4");
      if (!eintragZuTermin("t4")) {
        const e = annaEintrag();
        Z.eintraege.unshift(e);
      }
      t.status = "eintrag";
      Z.ipad.ansicht = "eintrag";
      Z.mac.eintrag = "e-anna";
    }
    if (Z.geraet === "ipad") render();
  }, 850);
}

/* ---------- Aktionen ---------- */
function antwortGeben(e, i) {
  const a = e.rueckfrage.antworten[i];
  if (a.anderer) {
    meldung("In der echten App öffnet sich hier das Zahnschema zur Auswahl.");
    return;
  }
  e.antwort = a.text;
  if (a.feld) {
    const f = e.felder.find((x) => x[0] === a.feld);
    if (f) f[1] += a.anhang;
  }
  if (a.zahn) e.antwortZahn = a.zahn;
  meldung(a.feld ? `Übernommen: ${a.text}` : "Wird nicht dokumentiert.");
}

function freigeben(e) {
  e.status = "freigegeben";
  const t = e.termin && termin(e.termin);
  if (t) t.status = "eintrag";
  meldung("Freigegeben. Im echten System geht der Eintrag jetzt an die Ordinationssoftware, das Audio wird gelöscht.");
}

const AKTIONEN = {
  geraet(w) { Z.geraet = w; },
  neustart() { stoppeUhren(); const g = Z.geraet; Z = anfangsZustand(); Z.geraet = g; meldung("Vorschau zurückgesetzt."); },
  ueber() { ueberDialog(); return false; },
  dialogZu() { dialogZu(); bioWeiter = null; return false; },
  bioOk() {
    const el = document.querySelector("#bio");
    if (el) el.classList.add("ok");
    setTimeout(() => { dialogZu(); if (bioWeiter) bioWeiter(); bioWeiter = null; render(); }, 450);
    return false;
  },
  nicht() { meldung("Dieser Knopf ist in der Vorschau nicht belegt."); return false; },
  anhoeren() { meldung("In der Vorschau gibt es kein Audio. Im echten System wird das Audio nach der Freigabe gelöscht."); return false; },
  nurAnna() { meldung("In der Vorschau ist nur die Akte von Anna Muster ausgefüllt."); return false; },

  // Mac
  mac(w) { Z.mac.ansicht = w; if (w === "freigaben") Z.mac.filter = "offen"; },
  akte() { Z.mac.ansicht = "akte"; },
  filter(w) { Z.mac.filter = w; Z.mac.eintrag = null; },
  eintrag(_, id) {
    const e = eintrag(id);
    Z.mac.ansicht = "freigaben";
    Z.mac.filter = e.status === "freigegeben" ? "freigegeben" : "offen";
    Z.mac.eintrag = id;
  },
  termin(_, id) {
    const t = termin(id);
    const e = eintragZuTermin(id);
    if (e) return AKTIONEN.eintrag(null, e.id);
    if (t.patient) { Z.mac.ansicht = "akte"; return; }
    const s = status(t);
    meldung(`${t.name}, ${SLOTS[t.slot]}, ${t.was}: ${STATUS[s][1]}.${s === "aufnahme" ? " Die Aufnahme in Raum 2 ist nur Kulisse." : ""}`);
    return false;
  },
  praxis(w) { Z.praxis = w; },

  // gemeinsam
  antwort(w, id) { antwortGeben(eintrag(id), Number(w)); },
  freigeben(_, id) {
    const e = eintrag(id);
    biometrie(Z.geraet === "ipad" ? "face" : "touch", () => {
      freigeben(e);
      if (Z.geraet === "ipad") {
        Z.ipad.ansicht = "tag";
        const n = naechsterTermin();
        if (n) Z.ipad.gewaehlt = n.id;
      } else {
        const naechster = offeneEintraege()[0];
        Z.mac.eintrag = naechster ? naechster.id : e.id;
        if (!naechster) Z.mac.filter = "freigegeben";
      }
    });
    return false;
  },

  // iPad
  person(w) { Z.ipad.person = w; Z.ipad.pin = ""; },
  ziffer(w) {
    if (!Z.ipad.person || Z.ipad.pin.length >= 4) return false;
    Z.ipad.pin += w;
    if (Z.ipad.pin.length === 4) {
      render();
      setTimeout(() => {
        Z.ipad.angemeldet = Z.ipad.person;
        Z.ipad.ansicht = "tag";
        Z.ipad.pin = "";
        const n = naechsterTermin();
        Z.ipad.gewaehlt = n ? n.id : "t4";
        render();
      }, 250);
      return false;
    }
  },
  loeschen() { Z.ipad.pin = Z.ipad.pin.slice(0, -1); },
  abmelden() { Z.ipad = { ...anfangsZustand().ipad, gewaehlt: Z.ipad.gewaehlt }; },
  waehlen(_, id) { Z.ipad.gewaehlt = id; },
  aufnahmeStart(_, id) {
    if (id !== "t4") { meldung("In der Vorschau ist nur der Termin von Anna Muster (09:30) durchgespielt."); return false; }
    const t = termin(id);
    t.status = "aufnahme";
    Z.ipad.ansicht = "aufnahme";
    Z.ipad.sekunden = 0;
    Z.ipad.pausiert = false;
    aufnahmeStarten();
  },
  ohneAufnahme() { meldung("Dann wird der Termin ohne Mitschnitt dokumentiert, wie bisher."); return false; },
  pause() { Z.ipad.pausiert = !Z.ipad.pausiert; },
  beenden() {
    termin(Z.ipad.gewaehlt).status = "verarbeitung";
    Z.ipad.ansicht = "verarbeitung";
    verarbeitungStarten();
  },
  eintragIpad(_, id) { Z.ipad.gewaehlt = id; Z.ipad.ansicht = "eintrag"; },
  zurueckTag() { Z.ipad.ansicht = "tag"; },
  spaeterMac() { Z.ipad.ansicht = "tag"; meldung("Der Eintrag wartet am Mac unter „Freigaben“."); },
};

document.addEventListener("click", (ev) => {
  const el = ev.target.closest("[data-aktion]");
  if (!el || el.disabled) return;
  const fn = AKTIONEN[el.dataset.aktion];
  if (!fn) return;
  const ergebnis = fn(el.dataset.wert, el.dataset.id);
  if (ergebnis !== false) render();
});
document.addEventListener("keydown", (ev) => {
  if (ev.key === "Escape" && !document.getElementById("dialog").hidden) { dialogZu(); bioWeiter = null; return; }
  if (ev.key === "Enter" && ev.target.matches("tr[data-aktion]")) ev.target.click();
  // Ziffern am Anmeldebildschirm auch über die Tastatur
  if (Z.geraet === "ipad" && Z.ipad.ansicht === "anmeldung" && document.getElementById("dialog").hidden) {
    if (/^[0-9]$/.test(ev.key) && Z.ipad.person) { if (AKTIONEN.ziffer(ev.key) !== false) render(); }
    if (ev.key === "Backspace") { AKTIONEN.loeschen(); render(); }
  }
});
document.getElementById("dialog").addEventListener("click", (ev) => {
  if (ev.target.id === "dialog") { dialogZu(); bioWeiter = null; }
});

render();
ueberDialog();
