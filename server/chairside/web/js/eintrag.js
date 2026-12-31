// Entwurf → Zeilen für die Anzeige. Gleiche Reihenfolge und Wörter wie in den Apps (EintragModell.swift)
// und im Kartei-Text (server/chairside/kartei.py).

const ZUSTIMMUNG = { zugestimmt: "Zugestimmt", abgelehnt: "Abgelehnt", bedenkzeit: "Bedenkzeit erbeten" };
const SICHERHEIT = { gesichert: "Gesichert", verdacht: "Verdacht", ausgeschlossen: "Ausgeschlossen", zustand_nach: "Zustand nach" };
const AUFGABE = { termin: "Termin", kostenvoranschlag: "Kostenvoranschlag", labor: "Labor", rezept: "Rezept",
  ueberweisung: "Überweisung", rueckruf: "Rückruf", sonstiges: "Sonstiges" };
const ANAMNESE = { beschwerden: "Beschwerden", medikament: "Medikament", allergie: "Allergie", vorerkrankung: "Vorerkrankung" };
const UNTERSUCHUNG = { klinisch: "klinisch", tastbefund: "Tastbefund", ultraschall: "Ultraschall", harnbefund: "Harn",
  labor: "Labor", harnflussmessung: "Harnflussmessung", zystoskopie: "Zystoskopie", bildgebung: "Bildgebung", histologie: "Histologie" };
const ORGAN = { niere: "Niere", harnleiter: "Harnleiter", blase: "Blase", prostata: "Prostata", harnroehre: "Harnröhre",
  penis: "Penis", hoden: "Hoden", nebenhoden: "Nebenhoden" };

const verbinde = (teile, trenner = " ") => teile.filter(Boolean).join(trenner);
const organOrt = (d) => verbinde([ORGAN[d.organ], d.seite]);
// Therapien, die nicht an einem Zahn hängen müssen, bekommen kein „Zahn ?“ (wie kartei.py)
const OHNE_ZAHN = new Set(["pzr", "abdruck", "kontrolle", "roentgen", "anaesthesie", "provisorium", "sonstiges"]);

function zahnOrt(d) {
  const fl = (d.flaechen || []).join("");
  if (!d.zahn_fdi && !fl && OHNE_ZAHN.has(d.typ)) return "";
  return verbinde([d.zahn_fdi || "Zahn ?", fl]);
}

function diagnose(d) {
  const t = { verdacht: `Verdacht auf ${d.text}`, ausgeschlossen: `${d.text} ausgeschlossen`, zustand_nach: `Zustand nach: ${d.text}` };
  return verbinde([t[d.sicherheit] || d.text, d.seite]);
}

function medikament(m) {
  if (!m) return "";
  const aktion = m.aktion === "geaendert" ? "geändert" : m.aktion;
  return verbinde([m.name, m.dosierung, m.dauer, aktion && `(${aktion})`]);
}

/** Liste von { titel, text, belege, pfad?, roh?, zahn? }. `pfad`/`roh`: Text lässt sich bearbeiten. */
export function zeilen(e) {
  const z = [];
  const uro = e.fach === "urologie";
  const plus = (titel, text, belege, pfad, roh, extra) => z.push({ titel, text, belege: belege || [], pfad, roh, ...extra });
  const annahme = (d, pfad) => (d.zahn_angenommen && d.zahn_fdi ? { zahn: { pfad, fdi: d.zahn_fdi } } : {});

  if (e.kurzfassung) plus("Kurzfassung", e.kurzfassung.text, e.kurzfassung.belege, "/kurzfassung/text", e.kurzfassung.text);
  if (e.anlass) plus("Anlass", e.anlass.text, e.anlass.belege, "/anlass/text", e.anlass.text);
  (e.anamnese_aenderungen || []).forEach((a, i) =>
    plus("Anamnese", ANAMNESE[a.art] ? `${ANAMNESE[a.art]}: ${a.text}` : a.text, a.belege, `/anamnese_aenderungen/${i}/text`, a.text));
  (e.befunde || []).forEach((b, i) => {
    const ort = uro ? verbinde([UNTERSUCHUNG[b.untersuchung], organOrt(b)]) : zahnOrt(b);
    plus("Befund", b.beschreibung, b.belege, `/befunde/${i}/beschreibung`, b.beschreibung, { ort, ...annahme(b, `/befunde/${i}`) });
    (b.messwerte || []).forEach((m, j) =>
      plus("Befund", verbinde([m.name, m.wert, m.einheit]), [], `/befunde/${i}/messwerte/${j}/wert`, m.wert));
  });
  (e.diagnosen || []).forEach((d, i) => plus("Diagnose", diagnose(d), d.belege, `/diagnosen/${i}/text`, d.text));
  (e.therapie || []).forEach((t, i) => {
    const an = t.anaesthesie && verbinde(["Anästhesie", t.anaesthesie.art, t.anaesthesie.praeparat, t.anaesthesie.menge]);
    plus("Therapie", verbinde([t.beschreibung, t.material, an, medikament(t.medikament)], " · "), t.belege,
      `/therapie/${i}/beschreibung`, t.beschreibung, { ort: uro ? organOrt(t) : zahnOrt(t), ...annahme(t, `/therapie/${i}`) });
  });
  (e.aufklaerung || []).forEach((a, i) => {
    const p = `/aufklaerung/${i}`;
    plus("Aufklärung", `${a.thema}: ${a.inhalt}`, a.belege, `${p}/inhalt`, a.inhalt);
    for (const [liste, name] of [["risiken", "Risiko"], ["alternativen", "Alternative"], ["kosten", "Kosten"]]) {
      (a[liste] || []).forEach((x, j) => plus("Aufklärung", `${name}: ${x.text}`, x.belege, `${p}/${liste}/${j}/text`, x.text));
    }
    (a.fragen || []).forEach((q, j) =>
      plus("Aufklärung", `Frage: ${q.frage}${q.antwort ? ` – ${q.antwort}` : ""}`, q.belege, `${p}/fragen/${j}/antwort`, q.antwort || ""));
    if (a.zustimmung) plus("Aufklärung", `Entscheidung: ${ZUSTIMMUNG[a.zustimmung.ergebnis] || a.zustimmung.ergebnis}`, a.zustimmung.belege);
  });
  if (e.folgetermin) {
    plus("Folgetermin", verbinde([e.folgetermin.wann, e.folgetermin.zweck], " · "), e.folgetermin.belege, "/folgetermin/wann", e.folgetermin.wann);
  }
  (e.aufgaben || []).forEach((a, i) =>
    plus("Aufgaben", `${AUFGABE[a.art] || a.art}: ${a.text}${a.frist ? ` (${a.frist})` : ""}`, a.belege, `/aufgaben/${i}/text`, a.text));
  return z;
}

const FREITEXT = {
  zahn_unklar: ["Anderer Zahn", "Zahn nach FDI, z. B. 36"],
  flaeche_unklar: ["Flächen angeben", "Flächen, z. B. MOD"],
  wert_unklar: ["Anderer Wert", "Zahl, z. B. 4,8"],
};

/** Antworten auf eine Rückfrage, Vorschläge zuerst */
export function antworten(r) {
  const titel = (k) => {
    if (r.typ === "zustimmung_unklar") return ZUSTIMMUNG[k] || k;
    if (r.typ === "diagnose_unklar") return SICHERHEIT[k] || k;
    return r.typ === "seite_unklar" ? k[0].toUpperCase() + k.slice(1) : k;
  };
  const a = r.knoepfe.map((k) => ({ titel: titel(k), art: "vorschlag", wert: k, haupt: true }));
  if (FREITEXT[r.typ]) a.push({ titel: FREITEXT[r.typ][0], freitext: FREITEXT[r.typ][1] });
  else a.push({ titel: r.typ === "seite_unklar" ? "Ohne Seitenangabe" : "Ja, stimmt so", art: "bestaetigt", haupt: !a.length });
  a.push({ titel: "Nicht dokumentieren", art: "nicht_dokumentieren" });
  return a;
}

export function antwortText(r) {
  if (r.antwort_art === "nicht_dokumentieren") return "Nicht dokumentiert";
  if (r.antwort_art === "bestaetigt") return "Bestätigt";
  return ZUSTIMMUNG[r.antwort] || SICHERHEIT[r.antwort] || r.antwort || "Beantwortet";
}

export const inArbeit = (s) => ["angelegt", "aufnahme", "nachlauf", "extraktion", "pruefung"].includes(s);
export const wartetAufEinfuegen = (s) => ["freigegeben", "uebergabe", "uebergabe_fehler"].includes(s);
export const uebergeben = (s) => ["uebertragen", "abgeschlossen"].includes(s);

/** [Statusart, Wort] für das Badge, wie in Status.swift */
export function status(s, rueckfragen = 0) {
  if (s === "aufnahme") return ["aufnahme", "Aufnahme"];
  if (["nachlauf", "extraktion", "pruefung"].includes(s)) return ["neutral", "In Arbeit"];
  if (s === "rueckfragen") return ["offen", rueckfragen > 1 ? `${rueckfragen} Rückfragen` : rueckfragen ? "1 Rückfrage" : "Rückfrage"];
  if (s === "bereit") return ["neutral", "Bereit"];
  if (wartetAufEinfuegen(s)) return ["offen", "Einfügen offen"];
  if (uebergeben(s)) return ["ok", "Freigegeben"];
  if (s === "abgebrochen") return ["neutral", "Abgebrochen"];
  return ["neutral", s === "angelegt" ? "Angelegt" : s];
}
