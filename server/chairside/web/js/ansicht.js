// Hauptfenster. Ausgelegt für einen 5:4-Monitor (1280 × 1024, im Browser bleiben etwa 1280 × 880).
import { STILL_DB, mikrofone, mikrofonWahl } from "./aufnahme.js";
import { kopplungscode } from "./block.js";
import { badge, dauer, h, knopf, symbol, uhrzeit } from "./dom.js";
import { antworten, antwortText, inArbeit, status, uebergeben, wartetAufEinfuegen, zeilen } from "./eintrag.js";
import { anteil, leisteAuto, leisteMoeglich, leisteOffen, leisteSchliessen, leisteZeigen } from "./leiste.js";
import * as m from "./modell.js";
import { z } from "./modell.js";

const app = document.getElementById("app");
let laufend = null; // Teile, die sich während der Aufnahme ständig ändern

const statusBadge = (s, n) => badge(...status(s, n));
const ladekreis = () => h("span.lade", { "aria-hidden": "true" });
const fehlerbox = () => z.fehler && h("p.meldung.fehler", { role: "alert" }, z.fehler);
const initialen = (name) => name.split(/\s+/).filter((w) => /^\p{Lu}/u.test(w)).map((w) => w[0]).slice(-2).join("") || name[0];

// ── Dialog ───────────────────────────────────────────────────────────────
function dialog(titel, inhalt, fuss = []) {
  const d = h("dialog", { "aria-label": titel, onclose: () => d.remove() },
    h("form.dialog", { method: "dialog" }, h("h2", {}, titel), inhalt, h("div.dialog-fuss", {}, knopf("", "Abbrechen", () => d.close()), fuss)));
  document.body.append(d);
  d.showModal();
  return d;
}

function eingabeDialog(titel, { text = "", mehrzeilig = false, platzhalter = "", belege = [], muster, falsch, fertig }) {
  const feld = h(mehrzeilig ? "textarea" : "input", { value: text, placeholder: platzhalter, "aria-label": titel, rows: 5, autocomplete: "off", autofocus: true });
  const warnung = h("p.fehlertext", { role: "alert" });
  const los = (e) => {
    e?.preventDefault();
    const wert = feld.value.trim();
    if (!wert || (muster && !muster.test(wert))) { warnung.textContent = falsch || "Bitte etwas eingeben."; return feld.focus(); }
    d.close();
    if (wert !== text) fertig(wert);
  };
  const d = dialog(titel, [belege.map((b) => h("p.zitat", {}, `„${b.zitat}“`)), feld, warnung], [h("button.knopf.primaer", { type: "submit" }, "Übernehmen")]);
  d.querySelector("form").addEventListener("submit", los);
}

/** PIN-Feld: bei der letzten Ziffer geht es los, kein Enter nötig. */
function pinFeld(fertig, aus = false) {
  const f = h("input.pin", {
    type: "password", inputmode: "numeric", autocomplete: "off", maxlength: m.PIN_LAENGE, "aria-label": "PIN", disabled: aus, "data-f": "pin",
    oninput: async () => {
      f.value = f.value.replace(/\D/g, "");
      if (f.value.length < m.PIN_LAENGE) return;
      const pin = f.value;
      f.value = "";
      await fertig(pin);
    },
  });
  return f;
}

// ── Kopplung und Anmeldung ───────────────────────────────────────────────
const karteMitte = (...inhalt) => h("main.mitte", {}, h("section.anmeldung", {}, h("img", { src: "icon-192.png", alt: "", width: 48, height: 48 }), inhalt));

function unsicher() {
  return karteMitte(h("h1", {}, "Bitte über https öffnen"),
    h("p", {}, "Der Browser gibt Mikrofon und Schlüssel nur auf einer gesicherten Seite frei. Die Adresse muss mit https:// beginnen und das Praxis-Zertifikat muss auf diesem PC installiert sein."),
    h("p.leise", {}, "Anleitung: docs/raum-pc.md. Geeignet sind Edge und Chrome."));
}

function koppeln() {
  const ausLink = kopplungscode(location.hash.startsWith("#code=") ? location.hash : "");
  const feld = h("input.code", { value: ausLink, "aria-label": "Kopplungscode", placeholder: "Kopplungscode", autocomplete: "off", spellcheck: "false", "data-f": "code" });
  return karteMitte(h("h1", {}, "Diesen PC koppeln"),
    h("p", {}, "Den Code erzeugt der Admin für diesen Raum. Er gilt 10 Minuten und nur einmal."),
    h("form.reihe", {
      onsubmit: async (e) => {
        e.preventDefault();
        const code = kopplungscode(feld.value);
        if (code && (await m.koppeln(code))) history.replaceState(null, "", location.pathname);
      },
    }, feld, h("button.knopf.primaer.hoch", { type: "submit", disabled: z.beschaeftigt }, "Koppeln")),
    fehlerbox());
}

function anmelden() {
  const p = z.kacheln.find((k) => k.kuerzel === z.person);
  return karteMitte(h("h1", {}, p ? p.anzeigename : "Wer arbeitet hier?"),
    z.hinweis && !p && h("p.leise", {}, z.hinweis),
    p ? [h("p", {}, "PIN eingeben"), pinFeld(m.anmelden, z.beschaeftigt), fehlerbox(), knopf("", "Andere Person", () => m.waehlePerson(null))]
      : [h("div.kacheln", {}, z.kacheln.map((k) =>
        h("button.kachel", { type: "button", onclick: () => m.waehlePerson(k.kuerzel) }, h("span.avatar", { "aria-hidden": "true" }, initialen(k.anzeigename)), k.anzeigename))),
      fehlerbox(), z.fehler && knopf("", "Noch einmal versuchen", m.neuLaden)]);
}

// ── Rahmen ───────────────────────────────────────────────────────────────
function kopf() {
  return h("header.kopf", {},
    h("strong", {}, z.raum?.name || "Kein Raum"),
    h("span.leise", {}, new Date().toLocaleDateString("de-AT", { weekday: "long", day: "numeric", month: "long" })),
    h("span.fueller"),
    leisteMoeglich && knopf("", leisteOffen() ? "Leiste schließen" : "Leiste zeigen", leisteOffen() ? leisteSchliessen : leisteZeigen, { ico: "leiste" }),
    knopf("", "Einstellungen", einstellungen, { ico: "regler" }),
    knopf("", `${z.ich.anzeigename} abmelden`, () => m.sperren(), { disabled: Boolean(z.aufnahme) }));
}

async function einstellungen() {
  const da = await mikrofone().catch(() => []);
  const wahl = mikrofonWahl.get();
  const namen = [...new Set([...da.map((d) => d.label), ...(wahl ? [wahl] : [])])];
  const auswahl = h("select", { id: "mikro", onchange: (e) => mikrofonWahl.set(e.target.value) },
    h("option", { value: "" }, "Automatisch (DJI, sonst Windows-Standard)"), namen.map((n) => h("option", { value: n, selected: n === wahl }, n)));
  const schalter = (text, an, tun) => h("label.schalter", {}, h("input", { type: "checkbox", checked: an, onchange: (e) => tun(e.target.checked) }), text);
  const d = dialog("Einstellungen", [
    h("label", { for: "mikro" }, "Mikrofon"), auswahl,
    h("p.leise", {}, namen.length ? "Gilt ab der nächsten Aufnahme an diesem PC." : "Die Namen der Mikrofone zeigt der Browser erst nach der ersten Aufnahme."),
    leisteMoeglich && schalter("Beim Start der Aufnahme die Leiste zeigen", leisteAuto.get(), leisteAuto.set),
    z.ich.rollen.includes("arzt") && schalter("Nach der Aufnahme gleich hier prüfen", z.ich.einstellungen.nach_aufnahme === "sofort",
      (an) => m.nachAufnahme(an ? "sofort" : "spaeter")),
  ]);
  d.querySelector(".dialog-fuss .knopf").textContent = "Fertig";
}

// ── Tagesplan ────────────────────────────────────────────────────────────
function terminBadge(t) {
  const s = t.behandlung?.status;
  if (s && s !== "abgebrochen") return statusBadge(s);
  return t.patient?.einwilligung ? badge("neutral", "Geplant") : badge("offen", "Einwilligung fehlt");
}

function plan() {
  if (!z.raum) {
    return h("main.leer", {}, h("h1", {}, "Dieser PC gehört zu keinem Raum"),
      h("p", {}, "Bitte mit einem Kopplungscode für einen Raum neu koppeln."));
  }
  const t = m.gewaehlt();
  return h("main.plan", {},
    h("nav.liste", { "aria-label": "Termine heute", "data-s": "liste" },
      m.gruppen().map(([name, termine]) => [h("h2", {}, name), termine.map((x) =>
        h("button.termin", { type: "button", "aria-pressed": String(x.termin_id === z.auswahl), "data-f": x.termin_id, onclick: () => m.waehle(x.termin_id) },
          h("span.zahl.zeit", {}, uhrzeit(x.beginn)), h("span.name", {}, m.patientName(x)), terminBadge(x)))]),
      !z.termine.length && h("p.leise", {}, "Heute keine Termine in diesem Raum.")),
    h("section.detail", {},
      z.hinweis && h("p.meldung.ok", { role: "status" }, z.hinweis), fehlerbox(),
      t ? termin(t) : h("p.leise", {}, "Links einen Termin wählen.")));
}

function termin(t) {
  const was = m.moeglich(t);
  const letztes = t.letzte_kurzfassung;
  return [
    h("div.titelzeile", {}, h("h1", {}, m.patientName(t)), terminBadge(t)),
    h("p.leise", {}, [`${uhrzeit(t.beginn)}–${uhrzeit(t.ende)}`, t.titel, m.behandler(t.behandler_id)].filter(Boolean).join(" · ")),
    letztes && h("div.letztes", {}, h("h3", {}, `Letztes Mal, ${new Date(letztes.datum).toLocaleDateString("de-AT")}`), h("p", {}, letztes.text)),
    h("span.fueller"),
    was === "aufnehmen" && [
      h("p", {}, "Beide Sender eingeschaltet und angesteckt?"),
      knopf("primaer.riesig", "Aufnahme starten", () => { if (leisteAuto.get()) leisteZeigen(); m.aufnahmeStarten(t); },
        { ico: "mikro", disabled: z.beschaeftigt, "data-haupt": true, "data-f": "haupt" }),
      h("p.leise.mittig", {}, "oder Leertaste eine Sekunde halten"),
      z.testmodus && knopf("", "Beispielgespräch einspielen (nur Testmodus)", () => m.beispielEinspielen(t), { disabled: z.beschaeftigt }),
    ],
    was === "einwilligung" && h("p.meldung.offen", {}, "Ohne gültige Einwilligung keine Aufnahme. Die Einwilligung wird in der Zentrale erfasst."),
    was === "haengt" && [h("p.meldung.offen", {}, "Am Server ist noch eine Aufnahme offen, aber nicht in diesem Fenster."),
      knopf("riesig", "Aufnahme beenden", () => m.haengendeBeenden(t), { disabled: z.beschaeftigt })],
    was === "oeffnen" && knopf("primaer.riesig", "Eintrag öffnen", () => m.oeffnen(t), { disabled: z.beschaeftigt, "data-f": "haupt" }),
  ];
}

// ── Aufnahme ─────────────────────────────────────────────────────────────
function aufnahme() {
  const a = z.aufnahme;
  const p = a.phase === "pausiert";
  laufend = { zeit: h("div.zahl.uhr", { role: "timer" }), balken: [], netz: h("span.leise") };
  const pegel = (name) => {
    const b = h("i");
    const text = h("span.leise");
    laufend.balken.push([b, text]);
    return h("div.pegel", {}, h("span", {}, name), h("div.spur", {}, b), text);
  };
  const warnungen = [
    a.mikroWeg && "Das Mikrofon ist getrennt. Empfänger wieder anstecken, die Aufnahme geht dann von selbst weiter.",
    a.kurzhinweis === "Kein Ton" && "Seit einigen Sekunden kommt kein Ton. Sind die Sender eingeschaltet?",
    a.mono && "Beide Sender liefern denselben Ton. Am Empfänger „Stereo“ einstellen, sonst lassen sich die Stimmen nicht trennen.",
    a.fehler,
  ].filter(Boolean);
  return h("main.aufnahme", {},
    h("div.titelzeile", {}, h("h1", {}, a.kontext.name), p ? badge("neutral", "Pausiert") : a.phase === "beendet" ? badge("neutral", "Beendet") : badge("aufnahme", "Aufnahme")),
    laufend.zeit,
    p && h("p.leise", {}, "In der Pause wird nichts aufgenommen."),
    a.phase !== "beendet" && h("div.pegelblock", {}, pegel(a.vertauscht ? "Patient:in" : "Ärzt:in"), pegel(a.vertauscht ? "Ärzt:in" : "Patient:in")),
    warnungen.map((w) => h("p.meldung.offen", { role: "status" }, w)), fehlerbox(),
    h("div.reihe", {}, h("span.leise", {}, `Mikrofon: ${a.eingang}`), h("span.fueller"), laufend.netz),
    h("span.fueller"),
    a.phase === "beendet"
      ? h("div.reihe", {}, ladekreis(), "Der Rest wird übertragen …", h("span.fueller"),
        a.stoppHaengt && knopf("", "Trotzdem beenden (Fehlendes zählt als Stille)", () => m.mitAufnahme((x) => x.ueberServerBeenden()), { disabled: z.beschaeftigt }))
      : [
        h("div.reihe", {},
          knopf("", "Sender vertauscht?", () => m.mitAufnahme((x) => x.vertauschen()), { ico: "tausch", disabled: z.beschaeftigt }),
          h("span.fueller"),
          a.behandlerId === z.ich?.benutzer_id && knopf("", "Verwerfen …", verwerfen, { disabled: z.beschaeftigt })),
        h("div.zwei", {},
          knopf("riesig", p ? "Weiter" : "Pause", m.pause, { ico: p ? "weiter" : "pause" }),
          knopf("rot.riesig", "Beenden", m.beenden, { ico: "stopp", "data-haupt": true })),
        h("p.leise.mittig", {}, "Leertaste eine Sekunde halten beendet die Aufnahme"),
      ]);
}

function verwerfen() {
  const d = dialog("Aufnahme verwerfen?", h("p", {}, "Es entsteht kein Eintrag, das Audio wird gelöscht. Das lässt sich nicht rückgängig machen."),
    [knopf("rot", "Verwerfen und löschen", () => { d.close(); m.mitAufnahme((a) => a.verwerfen()); })]);
}

function laufendes() {
  const a = z.aufnahme;
  if (!a || !laufend) return;
  laufend.zeit.textContent = dauer(a.sekunden);
  laufend.netz.textContent = a.verbunden ? (a.offen > 3 ? `Wird übertragen (${a.offen} s)` : "Mit dem Server verbunden")
    : "Keine Verbindung. Die Aufnahme läuft weiter und wird nachgeschickt.";
  [a.pegel.links, a.pegel.rechts].forEach((db, i) => {
    const [balken, text] = laufend.balken[i] || [];
    if (!balken) return;
    balken.style.transform = `scaleX(${anteil(db)})`;
    text.textContent = a.pegel.clip ? "zu laut" : db > STILL_DB ? "Ton da" : "still";
  });
}

// ── Prüfen ───────────────────────────────────────────────────────────────
let ton = null;
async function hoeren(abschnitt) {
  ton?.pause();
  try {
    const adresse = URL.createObjectURL(await m.hoerenAudio(abschnitt));
    ton = new Audio(adresse);
    ton.onended = ton.onpause = () => URL.revokeObjectURL(adresse);
    await ton.play();
  } catch (f) {
    dialog("Nachhören geht nicht", h("p", {}, f.message)).querySelector(".knopf").textContent = "Schließen";
  }
}

const zitat = (b) => h("p.zitat", {}, m.darfHoeren() && h("button.hoeren", { type: "button", "aria-label": "Stelle anhören", title: "Stelle anhören", onclick: () => hoeren(b.abschnitt) }, symbol("ton")),
  `„${b.zitat}“${b.zeit ? ` · bei ${b.zeit}` : ""}`);

function rueckfrage() {
  const offen = m.offeneFragen();
  if (!offen.length) return null;
  const nr = Math.min(z.frageNr, offen.length - 1);
  const r = offen[nr];
  return h("section.rueckfrage", { "aria-label": "Rückfrage" },
    h("div.reihe", {}, h("h2", {}, symbol("frage"), r.frage), h("span.fueller"),
      offen.length > 1 && [h("span.zahl", {}, `${nr + 1} von ${offen.length}`),
        h("button.knopf.nur-ico", { type: "button", "aria-label": "Vorige Rückfrage", onclick: () => m.blaettern(-1) }, symbol("zurueck")),
        h("button.knopf.nur-ico", { type: "button", "aria-label": "Nächste Rückfrage", onclick: () => m.blaettern(1) }, symbol("vor"))]),
    r.zitate.map(zitat),
    m.darfBearbeiten()
      ? h("div.antworten", {}, antworten(r).map((a) => knopf(a.haupt ? "primaer.hoch" : "hoch", a.titel, () => (a.freitext
        ? eingabeDialog(a.titel, { platzhalter: a.freitext, belege: r.zitate, fertig: (w) => m.beantworten(r, "freitext", w) })
        : m.beantworten(r, a.art, a.wert)), { disabled: z.beschaeftigt })))
      : h("p", {}, `Nur ${m.behandler(z.eintrag.stand.behandler_id) || "die behandelnde Person"} kann antworten.`));
}

function feld(f) {
  const darf = m.darfBearbeiten();
  return h("div.feld", {},
    h("div.feldtext", {}, f.ort && h("strong.ort", {}, f.ort), h("span", {}, f.text),
      darf && f.pfad && h("button.textknopf", { type: "button", disabled: z.beschaeftigt,
        onclick: () => eingabeDialog(`${f.titel} ändern`, { text: f.roh, mehrzeilig: true, belege: f.belege, fertig: (w) => m.textAendern(f.pfad, w) }) }, "Ändern")),
    f.zahn && h("div.annahme", {}, h("span", {}, `Zahn ${f.zahn.fdi} angenommen, aus dem Gespräch davor`),
      darf && [knopf("", "Passt", () => m.zahnPasst(f.zahn), { disabled: z.beschaeftigt }),
        knopf("", "Anderer Zahn", () => eingabeDialog("Welcher Zahn?", { platzhalter: "Zahn nach FDI, z. B. 36", belege: f.belege,
          muster: /^([1-4][1-8]|[5-8][1-5])$/, falsch: "Bitte eine Zahnnummer nach FDI eingeben, z. B. 36.", fertig: (w) => m.zahnAendern(f.zahn, w) }), { disabled: z.beschaeftigt })]),
    f.belege.map(zitat));
}

function felder(e) {
  const nach = new Map();
  for (const f of zeilen(e.entwurf.inhalt)) nach.set(f.titel, [...(nach.get(f.titel) || []), f]);
  const darf = m.darfBearbeiten();
  const beantwortet = e.fragen.filter((r) => r.beantwortet);
  return h("div.eintrag", {},
    [...nach].map(([titel, liste]) => h("section.gruppe", {}, h("h3", {}, titel), h("div", {}, liste.map(feld)))),
    h("section.gruppe", {}, h("h3", {}, "Leistungen"), h("div", {}, e.entwurf.leistungen.length ? e.entwurf.leistungen.map((l) => {
      const weg = l.status === "gestrichen";
      return h("div.feld", {}, h("div.feldtext", {},
        h(`span.zahl${weg ? ".gestrichen" : ""}`, {}, [l.position, l.anzahl > 1 && `${l.anzahl}×`, l.zahn_fdi].filter(Boolean).join(" · ")),
        darf && h("button.textknopf", { type: "button", disabled: z.beschaeftigt, onclick: () => m.leistungUmschalten(l) }, weg ? "Wieder aufnehmen" : "Streichen")));
    }) : h("p.leise", {}, "Keine"))),
    beantwortet.length > 0 && h("section.gruppe", {}, h("h3", {}, "Beantwortet"), h("div", {}, beantwortet.map((r) =>
      h("div.feld", {}, h("div.feldtext", {}, h("span", {}, r.frage), h("strong", {}, antwortText(r))))))));
}

function einfuegen(e) {
  const block = (text, was, name) => [h("pre.kartei", { tabindex: 0, "aria-label": name }, text),
    knopf(e.kopiert === was ? "hoch" : "primaer.hoch", e.kopiert === was ? `${name} kopiert, noch einmal kopieren` : `${name} kopieren`, () => m.kopieren(window, was), { ico: e.kopiert === was ? "haken" : "kopie" })];
  return h("div.einfuegen", {}, block(e.kartei, "kartei", "Kartei-Text"), e.brief && block(e.brief, "brief", "Arztbrief"));
}

function pruefen() {
  const e = z.eintrag;
  const s = e.stand?.status;
  const meta = e.stand && [e.stand.dauer_ms && `${Math.max(1, Math.round(e.stand.dauer_ms / 60000))} min Aufnahme`, m.behandler(e.stand.behandler_id)].filter(Boolean).join(" · ");
  const wartet = !s || inArbeit(s);
  let mitte, fuss;
  if (wartet) {
    mitte = h("div.warten", {}, ladekreis(), h("p", {}, "Der Eintrag wird erstellt. Du kannst inzwischen in der Ordinationssoftware weiterarbeiten."),
      e.stand?.asr_fehler && h("p.meldung.offen", {}, `Die Spracherkennung hängt (${e.stand.asr_fehler}). Der Server versucht es weiter.`));
  } else if (s === "abgebrochen" || !e.entwurf) {
    mitte = h("p.leise", {}, s === "abgebrochen" ? "Diese Behandlung wurde abgebrochen. Es gibt keinen Eintrag." : "Die Inhalte dieser Behandlung sind schon gelöscht.");
  } else if (wartetAufEinfuegen(s)) {
    mitte = einfuegen(e);
    fuss = [h("p", {}, "Text in der Kartei mit Strg+V einfügen, dann hier bestätigen. Danach löscht der Server das Audio."),
      knopf("primaer.riesig", "In die Kartei eingefügt", m.eingefuegt, { ico: "haken", disabled: !e.kopiert || z.beschaeftigt })];
  } else {
    mitte = [e.stand.hinweis && h("p.meldung.offen", {}, e.stand.hinweis), rueckfrage(), felder(e)];
    if (uebergeben(s)) fuss = [h("p", {}, "Eingefügt. Das Audio ist gelöscht."), knopf("primaer.riesig", "Zum Tagesplan", m.zumPlan)];
    else {
      const n = m.offeneFragen().length;
      const wer = m.behandler(e.stand.behandler_id) || "Die behandelnde Person";
      fuss = [
        !m.darfBearbeiten() ? h("p", {}, `${wer} muss sich anmelden, um diesen Eintrag freizugeben.`)
          : n > 0 && h("p", {}, n === 1 ? "Noch eine Rückfrage, dann ist die Freigabe möglich." : `Noch ${n} Rückfragen, dann ist die Freigabe möglich.`),
        m.darfBearbeiten() && knopf("primaer.riesig", "Mit PIN freigeben", freigabe, { ico: "schloss", disabled: !m.darfFreigeben() || z.beschaeftigt }),
      ];
    }
  }
  return h("main.pruefen", {},
    h("div.pruefkopf", {}, knopf("", "Tagesplan", m.zumPlan, { ico: "zurueck" }), h("h1", {}, e.name), h("span.leise", {}, meta), h("span.fueller"), s && statusBadge(s, e.stand.offene_rueckfragen)),
    h("div.pruefmitte", { "data-s": `eintrag-${e.id}-${wartetAufEinfuegen(s)}`, tabindex: -1 }, fehlerbox(), mitte),
    fuss && h("footer.fuss", {}, fuss));
}

function freigabe() {
  const { id, entwurf: { version } } = z.eintrag;
  const warnung = h("p.fehlertext", { role: "alert" });
  const feld = pinFeld(async (pin) => {
    feld.disabled = true;
    const ok = await m.freigeben(pin, version);
    // Eintrag inzwischen geändert: Eingabe zu, damit der neue Stand wieder zu sehen ist
    if (ok || z.eintrag?.id !== id || z.eintrag.entwurf.version !== version) return d.close();
    warnung.textContent = z.fehler;
    m.fehlerWeg();
    feld.disabled = false;
    feld.focus();
  });
  const d = dialog("Eintrag freigeben", [h("p", {}, `Mit deiner PIN unterschreibst du genau diesen Stand des Eintrags für ${z.eintrag.name}.`), feld, warnung]);
  feld.focus();
}

// ── Zeichnen ─────────────────────────────────────────────────────────────
const SCHRITTE = {
  laden: () => karteMitte(ladekreis()), unsicher, koppeln, anmelden,
  plan: () => [kopf(), plan()], aufnahme: () => [kopf(), aufnahme()], pruefen: () => [kopf(), pruefen()],
};

export function zeichne(art) {
  if (art === "pegel") return laufendes();
  const alt = document.activeElement?.closest?.("#app [data-f]");
  const fokus = alt?.dataset.f;
  const wert = alt?.matches("input") ? alt.value : null;
  const rollen = Object.fromEntries([...app.querySelectorAll("[data-s]")].map((e) => [e.dataset.s, e.scrollTop]));
  laufend = null;
  if (!z.ich) document.querySelectorAll("dialog").forEach((d) => d.close());
  app.className = z.schritt;
  app.replaceChildren(...[SCHRITTE[z.schritt]()].flat());
  document.title = z.aufnahme ? "● Aufnahme – Chairside" : "Chairside";
  laufendes();
  for (const e of app.querySelectorAll("[data-s]")) e.scrollTop = rollen[e.dataset.s] || 0;
  const ziel = (fokus && app.querySelector(`[data-f="${fokus}"]`)) || app.querySelector("input.pin, input.code");
  if (ziel && !document.querySelector("dialog[open]")) {
    if (wert && ziel.matches("input.code")) ziel.value = wert;
    ziel.focus({ preventScroll: true });
  }
}
