// Zustand und Ablauf am Raum-PC: koppeln → anmelden → Tagesplan → Aufnahme → prüfen, freigeben, einfügen.
// Hauptfenster (ansicht.js) und Leiste (leiste.js) zeigen beide denselben Zustand.
import { anfrage, hole, sende, sitzung, wsAdresse } from "./api.js";
import { Aufnahme } from "./aufnahme.js";
import { inArbeit, uebergeben, wartetAufEinfuegen } from "./eintrag.js";
import * as geraet from "./geraet.js";

const SPERRE_NACH_MS = 5 * 60 * 1000; // wie am iPad (AppSperre.swift)
export const PIN_LAENGE = 6;

export const z = {
  schritt: "laden", // laden, unsicher, koppeln, anmelden, plan, aufnahme, pruefen
  geraet: null, kacheln: [], person: null, ich: null, raum: null, benutzer: {}, testmodus: false,
  termine: [], auswahl: null, aufnahme: null, eintrag: null, frageNr: 0,
  beschaeftigt: false, fehler: "", hinweis: "",
};

const beobachter = [];
export const beobachte = (f) => beobachter.push(f);
const melde = (art = "stand") => beobachter.forEach((f) => f(art));
export const beobachteMelden = () => melde();
export const fehlerWeg = () => { z.fehler = ""; melde(); };

const geheZu = (schritt) => { z.schritt = schritt; z.fehler = ""; };
const istArzt = () => Boolean(z.ich?.rollen.includes("arzt"));
export const behandler = (id) => z.benutzer[id]?.anzeigename || "";

/** Eine Aktion nach der anderen; Fehler landen sichtbar in `z.fehler`. */
async function tue(f) {
  if (z.beschaeftigt) return false;
  z.beschaeftigt = true;
  z.fehler = "";
  melde();
  try {
    await f();
    return true;
  } catch (e) {
    z.fehler = e.message;
    return false;
  } finally {
    z.beschaeftigt = false;
    melde();
  }
}

// ── Start, Kopplung, Anmeldung ───────────────────────────────────────────
export async function start() {
  if (!window.isSecureContext || !crypto.subtle || !navigator.mediaDevices) {
    geheZu("unsicher");
    return melde();
  }
  try {
    z.geraet = await geraet.laden();
  } catch {
    z.geraet = null;
  }
  if (z.geraet) await zurAnmeldung();
  else geheZu("koppeln");
  melde();
}

async function zurAnmeldung() {
  geheZu("anmelden");
  z.person = null;
  try {
    z.kacheln = await hole(`/anmelden/kacheln?geraet_id=${z.geraet.id}`);
  } catch (f) {
    if (f.code === "geraet_unbekannt") {
      await geraet.vergessen();
      z.geraet = null;
      geheZu("koppeln");
      z.fehler = "Dieser PC ist am Server nicht mehr gekoppelt. Bitte mit einem neuen Code koppeln.";
    } else z.fehler = f.message;
  }
}

export const neuLaden = () => tue(zurAnmeldung);

export const koppeln = (code) => tue(async () => {
  z.geraet = await geraet.koppeln(code);
  await zurAnmeldung();
});

export function waehlePerson(kuerzel) {
  z.person = kuerzel;
  z.fehler = "";
  melde();
}

export const anmelden = (pin) => tue(async () => {
  const a = await geraet.anmelden(z.geraet, z.person, pin);
  if (!a.rollen.some((r) => r === "arzt" || r === "assistenz")) {
    await sende("/abmelden").catch(() => {});
    sitzung.token = null;
    throw new Error("Am Raum-PC melden sich nur Ärzt:innen und Assistenz an.");
  }
  z.ich = a;
  z.hinweis = "";
  bedient();
  const [raeume, benutzer, system] = await Promise.all([hole("/raeume"), hole("/benutzer"), hole("/system/status")]);
  z.raum = raeume.find((r) => r.id === a.raum_id) || null;
  z.benutzer = Object.fromEntries(benutzer.map((b) => [b.id, b]));
  z.testmodus = Boolean(system.testmodus);
  geheZu(z.aufnahme ? "aufnahme" : "plan");
  await planLaden();
  ereignisseHoeren();
});

/** Zurück zur Anmeldung und alle Inhalte aus dem Speicher. Eine laufende Aufnahme bleibt davon unberührt. */
export async function sperren(hinweis = "") {
  if (z.aufnahme) return;
  if (sitzung.token) sende("/abmelden").catch(() => {});
  sitzung.token = null;
  ereignisse?.close();
  Object.assign(z, { ich: null, termine: [], auswahl: null, eintrag: null });
  await zurAnmeldung();
  z.hinweis = hinweis;
  melde();
}

sitzung.beiAblauf = () => {
  if (z.aufnahme) z.sitzungWeg = true;
  else if (z.ich) sperren("Die Anmeldung ist abgelaufen.");
};

let zuletztBedient = Date.now();
export const bedient = () => { zuletztBedient = Date.now(); };

// ── Tagesplan ────────────────────────────────────────────────────────────
export const gewaehlt = () => z.termine.find((t) => t.termin_id === z.auswahl);

export function moeglich(t) {
  const s = t.behandlung?.status;
  if (!s || s === "abgebrochen") return t.patient?.einwilligung ? "aufnehmen" : "einwilligung";
  return s === "angelegt" || s === "aufnahme" ? "haengt" : "oeffnen";
}

export function gruppen() {
  const jetzt = Date.now();
  const g = { Jetzt: [], Später: [], Erledigt: [] };
  for (const t of z.termine) {
    const s = t.behandlung?.status;
    const fertig = s && !["angelegt", "aufnahme", "abgebrochen"].includes(s);
    if (fertig) g.Erledigt.push(t);
    else if (s === "aufnahme" || (Date.parse(t.beginn) <= jetzt && jetzt < Date.parse(t.ende))) g.Jetzt.push(t);
    else if (Date.parse(t.ende) <= jetzt) g.Erledigt.push(t);
    else g.Später.push(t);
  }
  return Object.entries(g).filter(([, l]) => l.length);
}

/** Der Termin, um den es als Nächstes geht (für Vorauswahl und Leiste). */
export const naechster = () => {
  const offen = gruppen().filter(([n]) => n !== "Erledigt").flatMap(([, l]) => l);
  return offen.find((t) => moeglich(t) === "aufnehmen") || offen[0];
};

async function planLaden() {
  if (!z.raum) return;
  const neu = await hole(`/raeume/${z.raum.id}/tagesplan`);
  const anders = JSON.stringify(neu) !== JSON.stringify(z.termine);
  z.termine = neu;
  if (!gewaehlt()) z.auswahl = (naechster() || neu[0])?.termin_id || null;
  if (anders) melde();
}

export function waehle(id) {
  z.auswahl = id;
  z.hinweis = z.fehler = "";
  melde();
}

export const zumPlan = () => tue(async () => {
  z.eintrag = null;
  z.auswahl = null;
  geheZu("plan");
  await planLaden();
});

// ── Aufnahme ─────────────────────────────────────────────────────────────
export const aufnahmeStarten = (t) => tue(async () => {
  z.hinweis = "";
  const a = new Aufnahme(
    { name: patientName(t), termin: t.termin_id },
    (art) => { if (a.phase === "laeuft" || a.phase === "pausiert") bedient(); melde(art); },
    aufnahmeZuEnde,
  );
  await a.starten(t.termin_id);
  z.auswahl = t.termin_id;
  z.aufnahme = a;
  z.eintrag = null;
  geheZu("aufnahme");
});

async function aufnahmeZuEnde(a) {
  z.aufnahme = null;
  bedient();
  const verworfen = a.phase === "verworfen";
  const gleich = !verworfen && istArzt() && a.behandlerId === z.ich.benutzer_id && z.ich.einstellungen.nach_aufnahme === "sofort";
  geheZu(gleich ? "pruefen" : "plan");
  if (z.sitzungWeg) {
    z.sitzungWeg = false;
    return sperren("Aufnahme gespeichert. Bitte zum Prüfen neu anmelden.");
  }
  if (gleich) z.eintrag = { id: a.id, name: a.kontext.name };
  else {
    z.auswahl = null;
    z.hinweis = verworfen ? "Aufnahme verworfen. Das Audio ist gelöscht."
      : "Aufnahme gespeichert. Der Eintrag kann später geprüft und freigegeben werden.";
  }
  melde();
  await (gleich ? eintragLaden() : planLaden()).catch((f) => { z.fehler = f.message; melde(); });
}

// Pause und Beenden warten nie auf eine andere Aktion
export const pause = () => z.aufnahme?.pause();
export const beenden = () => z.aufnahme?.beenden();
export const mitAufnahme = (f) => tue(() => f(z.aufnahme));

/** Aufnahme, die am Server noch offen ist, aber nicht mehr in diesem Fenster (z. B. nach Stromausfall). */
export const haengendeBeenden = (t) => tue(async () => {
  const b = t.behandlung;
  if (b.status === "angelegt") await sende(`/behandlungen/${b.id}/abbrechen`, { grund: "Aufnahme nicht gestartet" });
  else await sende(`/behandlungen/${b.id}/stopp`, undefined, { einmalig: true });
  await planLaden();
});

export const beispielEinspielen = (t) => tue(async () => {
  const b = await sende("/test/beispielgespraech", { termin_id: t.termin_id });
  z.eintrag = { id: b.id, name: patientName(t) };
  geheZu("pruefen");
  await eintragLaden();
});

// ── Eintrag prüfen, freigeben, einfügen ──────────────────────────────────
export const patientName = (t) => t.patient?.anzeigename || t.patient?.externe_id || "Ohne Namen";

export const oeffnen = (t) => tue(async () => {
  z.eintrag = { id: t.behandlung.id, name: patientName(t) };
  z.hinweis = "";
  geheZu("pruefen");
  await eintragLaden();
});

const eigene = (e) => istArzt() && e?.stand?.behandler_id === z.ich.benutzer_id;
export const darfBearbeiten = () => eigene(z.eintrag) && ["rueckfragen", "bereit"].includes(z.eintrag.stand.status);
export const darfFreigeben = () => eigene(z.eintrag) && z.eintrag.stand.status === "bereit";
export const darfHoeren = () => istArzt() && z.eintrag?.stand?.audio_geloescht === false;
export const offeneFragen = () => (z.eintrag?.fragen || []).filter((r) => !r.beantwortet);

async function eintragLaden() {
  const e = z.eintrag;
  if (!e) return;
  const stand = await hole(`/behandlungen/${e.id}`);
  const neu = { stand };
  if (!stand.inhalte_geloescht && !inArbeit(stand.status) && stand.status !== "abgebrochen") {
    [neu.entwurf, neu.fragen] = await Promise.all([hole(`/behandlungen/${e.id}/entwurf`), hole(`/behandlungen/${e.id}/rueckfragen`)]);
    if (wartetAufEinfuegen(stand.status) || uebergeben(stand.status)) {
      neu.kartei = (await hole(`/behandlungen/${e.id}/kartei-text`)).text;
      if (neu.entwurf.inhalt.fach === "urologie") neu.brief = (await hole(`/behandlungen/${e.id}/arztbrief`)).text;
    }
  }
  if (z.eintrag !== e) return; // inzwischen ein anderer Eintrag offen oder gesperrt
  const vorher = JSON.stringify([e.stand, e.entwurf, e.fragen]);
  Object.assign(e, neu);
  if (vorher !== JSON.stringify([e.stand, e.entwurf, e.fragen])) melde();
}

/** Änderung am Entwurf; bei gleichzeitiger Änderung anderswo neu laden statt überschreiben. */
const aendern = (f) => tue(async () => {
  try {
    await f(z.eintrag);
  } catch (e) {
    if (e.code !== "version_veraltet") throw e;
    await eintragLaden();
    throw new Error("Der Eintrag wurde inzwischen geändert. Bitte noch einmal prüfen.");
  }
  await eintragLaden();
});

export const beantworten = (r, art, wert) => aendern(async (e) => {
  await sende(`/behandlungen/${e.id}/rueckfragen/${r.id}/antwort`, { art, wert }, { einmalig: true });
  z.frageNr = 0;
});

export function blaettern(um) {
  const n = offeneFragen().length;
  z.frageNr = (Math.min(z.frageNr, n - 1) + um + n) % n;
  melde();
}

const patch = (ops) => aendern((e) =>
  anfrage("PATCH", `/behandlungen/${e.id}/entwurf`, ops, { kopf: { "If-Match": String(e.entwurf.version) } }));

export const textAendern = (pfad, wert) => patch([{ op: "replace", path: pfad, value: wert }]);
export const zahnPasst = (a) => patch([{ op: "remove", path: `${a.pfad}/zahn_angenommen` }]);
export const zahnAendern = (a, fdi) =>
  patch([{ op: "replace", path: `${a.pfad}/zahn_fdi`, value: fdi }, { op: "remove", path: `${a.pfad}/zahn_angenommen` }]);

export const leistungUmschalten = (l) => aendern((e) =>
  anfrage("PATCH", `/behandlungen/${e.id}/leistungen/${l.id}`, { status: l.status === "gestrichen" ? "vorgeschlagen" : "gestrichen" }));

/** `gezeigt`: Version, die beim Öffnen der PIN-Eingabe auf dem Schirm stand. Nur die wird unterschrieben. */
export const freigeben = (pin, gezeigt) => aendern(async (e) => {
  const c = await sende(`/behandlungen/${e.id}/freigabe/challenge`);
  if (c.entwurf_version !== gezeigt) throw Object.assign(new Error(), { code: "version_veraltet" });
  await sende(`/behandlungen/${e.id}/freigabe`, { entwurf_version: gezeigt, challenge: c.challenge, methode: "pin", pin }, { einmalig: true });
});

/** `fenster`: das Fenster, in dem geklickt wurde. Nur das darf in die Zwischenablage schreiben. */
export const kopieren = (fenster, was = "kartei") => tue(async () => {
  try {
    await fenster.navigator.clipboard.writeText(z.eintrag[was]);
  } catch {
    throw new Error("Kopieren ging nicht. Text im großen Fenster markieren und mit Strg+C kopieren.");
  }
  z.eintrag.kopiert = was;
});

export const eingefuegt = () => aendern((e) => sende(`/behandlungen/${e.id}/uebergabe/bestaetigen`, undefined, { einmalig: true }));

export const hoerenAudio = (abschnitt) => hole(`/behandlungen/${z.eintrag.id}/abschnitte/${abschnitt}/audio`, { roh: true });

export const nachAufnahme = (wert) => tue(async () => {
  z.ich = { ...z.ich, ...(await anfrage("PUT", "/ich/einstellungen", { nach_aufnahme: wert })) };
});

// ── Aktuell halten ───────────────────────────────────────────────────────
async function auffrischen() {
  if (!z.ich || z.beschaeftigt) return;
  try {
    if (z.schritt === "pruefen") await eintragLaden();
    else await planLaden();
    if (z.netzWeg) { z.netzWeg = false; z.fehler = ""; melde(); }
  } catch (f) {
    if (f.code === "keine_verbindung" && !z.aufnahme) { z.netzWeg = true; z.fehler = f.message; melde(); }
  }
}

let ereignisse = null;
function ereignisseHoeren() {
  ereignisse?.close();
  const token = sitzung.token;
  const ws = new WebSocket(wsAdresse(`/ws/ereignisse?token=${encodeURIComponent(token)}`));
  ereignisse = ws;
  ws.onmessage = auffrischen;
  ws.onclose = () => setTimeout(() => ereignisse === ws && sitzung.token === token && ereignisseHoeren(), 5000);
}

let takt = 0;
setInterval(() => {
  if (!z.ich) return;
  if (!z.aufnahme && Date.now() - zuletztBedient > SPERRE_NACH_MS) return void sperren("Gesperrt, weil länger niemand am PC war.");
  const wartet = z.schritt === "pruefen" && (!z.eintrag?.stand || inArbeit(z.eintrag.stand.status));
  if (wartet || ++takt % 7 === 0) auffrischen();
}, 2000);
