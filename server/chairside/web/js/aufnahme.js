// Live-Aufnahme im Browser, Protokoll wie in docs/live-aufnahme.md und in der Mac-/iPad-App (Aufnahme.swift).
// Ein Block (1 s) bleibt im Arbeitsspeicher, bis der Server ihn bestätigt. Nichts davon landet auf der Festplatte.
import { ApiFehler, anfrage, sende, wsAdresse } from "./api.js";
import { RATE, baueBlock } from "./block.js";

const MIKRO = "chairside.mikrofon";
export const STILL_DB = -65;

const filterAus = { echoCancellation: false, noiseSuppression: false, autoGainControl: false };

export const mikrofonWahl = {
  get: () => localStorage.getItem(MIKRO) || "",
  set: (name) => (name ? localStorage.setItem(MIKRO, name) : localStorage.removeItem(MIKRO)),
};

/** Mikrofone mit Namen. Namen gibt der Browser erst nach der ersten Erlaubnis her. */
export async function mikrofone() {
  const alle = await navigator.mediaDevices.enumerateDevices();
  return alle.filter((d) => d.kind === "audioinput" && d.label && !["default", "communications"].includes(d.deviceId));
}

const FEHLER = {
  NotAllowedError: "Der Browser darf das Mikrofon nicht verwenden. Links neben der Adresse auf das Symbol klicken und das Mikrofon erlauben.",
  NotFoundError: "Kein Mikrofon gefunden. Steckt der Empfänger am PC?",
  NotReadableError: "Das Mikrofon ist belegt oder in Windows gesperrt (Einstellungen › Datenschutz › Mikrofon).",
};

/** `nur`: nach einem Ausfall mitten in der Aufnahme genau dieses Mikrofon, nie still auf ein anderes wechseln. */
async function oeffneMikrofon(nur) {
  const holen = (id) => navigator.mediaDevices.getUserMedia({
    audio: { ...filterAus, channelCount: { ideal: 2 }, ...(id ? { deviceId: { exact: id } } : {}) },
  });
  let strom = await holen();
  const da = await mikrofone();
  const wahl = nur || mikrofonWahl.get();
  const ziel = wahl ? da.find((d) => d.label === wahl) : da.find((d) => /dji|wireless mic/i.test(d.label));
  if (wahl && !ziel) {
    strom.getTracks().forEach((t) => t.stop());
    throw new Error(`Das gewählte Mikrofon „${wahl}“ ist nicht angesteckt. Empfänger prüfen oder in den Einstellungen ein anderes wählen.`);
  }
  if (ziel && ziel.deviceId !== strom.getAudioTracks()[0].getSettings().deviceId) {
    strom.getTracks().forEach((t) => t.stop());
    strom = await holen(ziel.deviceId);
  }
  return strom;
}

export class Aufnahme {
  /** `beiAenderung(art)`: "stand", wenn sich mehr als Zeit und Pegel geändert hat, sonst "pegel" (10-mal pro Sekunde). */
  constructor(kontext, beiAenderung, beiEnde) {
    this.kontext = kontext;
    this.beiAenderung = beiAenderung;
    this.beiEnde = beiEnde;
    this.phase = "bereit"; // bereit, laeuft, pausiert, beendet, fertig, verworfen
    this.sekunden = 0;
    this.pegel = { links: -120, rechts: -120, clip: false };
    this.mono = false;
    this.stillSeit = null;
    this.verbunden = false;
    this.stoppHaengt = false;
    this.vertauscht = false;
    this.eingang = "";
    this.mikroWeg = false;
    this.fehler = "";
    this.puffer = new Map();
    this.seq = 0;
    this.startSample = 0;
    this.stromZuEnde = false;
    this.verbindung = 0;
  }

  /** Knöpfe nur neu zeichnen, wenn nötig: Sonst ginge ein Klick verloren, der gerade gedrückt wird. */
  melde() {
    const bild = [this.phase, this.verbunden, this.kurzhinweis, this.stoppHaengt, this.vertauscht, this.mono, this.fehler, this.offen > 3].join("|");
    this.beiAenderung(bild === this.bild ? "pegel" : "stand");
    this.bild = bild;
  }

  get offen() { return this.puffer.size; }
  get aktiv() { return this.phase === "laeuft" || this.phase === "pausiert" || this.phase === "beendet"; }
  get kurzhinweis() {
    if (this.mikroWeg) return "Mikrofon getrennt";
    if (!this.verbunden && this.phase !== "bereit") return "Keine Verbindung, läuft weiter";
    if (this.phase === "laeuft" && this.stillSeit && Date.now() - this.stillSeit > 8000) return "Kein Ton";
    return "";
  }

  /** Erst das Mikrofon, dann die Behandlung anlegen: Ohne Mikrofon soll kein Raum belegt bleiben. */
  async starten(terminId) {
    try {
      await this.mikrofonAn();
      const b = await sende("/behandlungen", { termin_id: terminId });
      this.id = b.id;
      this.behandlerId = b.behandler_id;
      this.token = b.aufnahme_token;
    } catch (f) {
      this.mikrofonAus();
      throw f instanceof ApiFehler || !FEHLER[f.name] ? f : new Error(FEHLER[f.name]);
    }
    this.phase = "laeuft";
    this.knoten.port.postMessage("start");
    this.verbinden();
    this.waechter = setInterval(() => this.wache(), 5000);
    this.geraetewechsel = () => this.mikroWeg && this.mikrofonNeu();
    navigator.mediaDevices.addEventListener("devicechange", this.geraetewechsel);
    this.wachbleiben();
    this.melde();
  }

  async mikrofonAn(nur) {
    this.strom = await oeffneMikrofon(nur);
    const spur = this.strom.getAudioTracks()[0];
    this.eingang = spur.label;
    this.ctx = new AudioContext({ sampleRate: RATE });
    await this.ctx.audioWorklet.addModule(new URL("./aufnehmer.worklet.js", import.meta.url));
    this.knoten = new AudioWorkletNode(this.ctx, "aufnehmer", {
      numberOfInputs: 1, numberOfOutputs: 1, channelCount: 2, channelCountMode: "explicit",
    });
    this.knoten.port.onmessage = ({ data }) => this.vomMikrofon(data);
    this.ctx.createMediaStreamSource(this.strom).connect(this.knoten);
    this.knoten.connect(this.ctx.destination); // Ausgang bleibt still, hält den Knoten am Laufen
    await this.ctx.resume();
    spur.onended = () => {
      this.mikroWeg = true;
      this.pegel = { links: -120, rechts: -120, clip: false };
      this.melde();
      this.mikrofonNeu();
    };
  }

  mikrofonAus() {
    const spur = this.strom?.getAudioTracks()[0];
    if (spur) { spur.onended = null; spur.stop(); }
    this.ctx?.close().catch(() => {});
    this.strom = this.ctx = null;
  }

  /** Empfänger war weg und ist wieder da: weitermachen. Höchstens die angefangene Sekunde geht verloren. */
  async mikrofonNeu() {
    if (this.wechselt || !["laeuft", "pausiert"].includes(this.phase)) return;
    this.wechselt = true;
    try {
      const altKnoten = this.knoten, altCtx = this.ctx;
      await this.mikrofonAn(this.eingang);
      altKnoten.port.onmessage = null;
      altCtx?.close().catch(() => {});
      if (!["laeuft", "pausiert"].includes(this.phase)) return this.mikrofonAus();
      this.mikroWeg = false;
      this.strom.getAudioTracks()[0].enabled = this.phase === "laeuft";
      if (this.phase === "laeuft") this.knoten.port.postMessage("start");
    } catch { /* bleibt getrennt, der nächste Gerätewechsel versucht es wieder */ } finally {
      this.wechselt = false;
      this.melde();
    }
  }

  async wachbleiben() {
    try { this.wach = await navigator.wakeLock?.request("screen"); } catch { /* nur ein Extra */ }
  }

  vomMikrofon(d) {
    if (d.typ === "stueck") {
      const seq = this.seq++;
      const block = baueBlock(seq, this.startSample, d.pcm);
      this.startSample += d.pcm.length / 2;
      this.sekunden = this.startSample / RATE;
      this.mono = d.mono && Math.max(this.pegel.links, this.pegel.rechts) > -55;
      this.puffer.set(seq, block);
      if (this.verbunden) this.ws.send(block);
      this.melde();
    } else if (d.typ === "pegel") {
      this.pegel = d;
      if (Math.max(d.links, d.rechts) > STILL_DB) this.stillSeit = null;
      else this.stillSeit ??= Date.now();
      this.melde();
    } else if (d.typ === "zuEnde") {
      this.stromEnde();
    }
  }

  stromEnde() {
    if (this.stromZuEnde) return;
    this.stromZuEnde = true;
    this.mikrofonAus();
    if (this.verbunden) this.stoppSenden();
  }

  pause() {
    if (this.phase === "laeuft") {
      this.phase = "pausiert";
      this.knoten.port.postMessage("pause");
    } else if (this.phase === "pausiert") {
      this.phase = "laeuft";
      this.knoten.port.postMessage("start");
    }
    this.stillSeit = null;
    const spur = this.strom?.getAudioTracks()[0];
    if (spur) spur.enabled = this.phase === "laeuft";
    this.pegel = { links: -120, rechts: -120, clip: false };
    this.melde();
  }

  beenden() {
    if (this.phase !== "laeuft" && this.phase !== "pausiert") return;
    this.phase = "beendet";
    this.stoppZeit = Date.now();
    this.knoten.port.postMessage("ende");
    // Antwortet der Audio-Thread nicht mehr (Gerät weg), trotzdem beenden
    setTimeout(() => this.stromEnde(), 1500);
    this.melde();
  }

  // ── Verbindung ────────────────────────────────────────────────────────
  verbinden() {
    const nr = ++this.verbindung;
    const ws = new WebSocket(wsAdresse(`/ws/aufnahme/${this.id}?aufnahme_token=${encodeURIComponent(this.token)}`));
    this.ws = ws;
    this.letzte = Date.now();
    ws.onmessage = (e) => {
      if (nr !== this.verbindung) return;
      this.letzte = Date.now();
      this.vomServer(JSON.parse(e.data));
    };
    ws.onclose = () => nr === this.verbindung && this.getrennt();
  }

  getrennt() {
    this.verbunden = false;
    this.verbindung++;
    this.ws?.close();
    if (!this.aktiv) return;
    setTimeout(() => this.aktiv && !this.verbunden && this.verbinden(), 2000);
    this.melde();
  }

  vomServer(n) {
    if (n.typ === "hallo") {
      this.verbunden = true;
      const fehlt = new Set(n.fehlt);
      for (const [seq, block] of [...this.puffer].sort((a, b) => a[0] - b[0])) {
        if (seq < n.naechste_seq && !fehlt.has(seq)) this.puffer.delete(seq);
        else this.ws.send(block);
      }
      if (this.stromZuEnde) this.stoppSenden();
    } else if (n.typ === "ack") {
      for (const seq of this.puffer.keys()) if (seq <= n.bis_seq) this.puffer.delete(seq);
    } else if (n.typ === "fehlt") {
      const verloren = n.seq.filter((s) => !this.puffer.has(s));
      n.seq.forEach((s) => this.puffer.has(s) && this.ws.send(this.puffer.get(s)));
      if (verloren.length) {
        this.fehler = `${verloren.length} s der Aufnahme fehlen am Server und sind hier nicht mehr vorhanden.`;
        this.stoppHaengt = true;
      } else this.stoppSenden();
    } else if (n.typ === "fehler") {
      if (n.code === "aufnahme_beendet") return this.fertig();
      if (n.seq != null && this.puffer.has(n.seq)) this.ws.send(this.puffer.get(n.seq));
      else if (n.code !== "befehl_unbekannt") this.fehler = `Der Server meldet: ${n.code}`;
    } else if (n.typ === "gestoppt") return this.fertig();
    this.melde();
  }

  stoppSenden() {
    if (this.phase === "beendet") this.ws.send('{"typ":"stopp"}');
  }

  wache() {
    if (this.verbunden) {
      if (Date.now() - this.letzte > 20000) this.getrennt();
      else this.ws.send('{"typ":"ping"}');
    }
    if (this.phase === "beendet" && Date.now() - this.stoppZeit > 20000) this.stoppHaengt = true;
    this.melde();
  }

  // ── Aktionen über REST ────────────────────────────────────────────────
  async ueberServerBeenden() {
    try {
      await sende(`/behandlungen/${this.id}/stopp`, undefined, { einmalig: true });
    } catch (f) {
      if (f.code !== "zustand_ungueltig") throw f;
    }
    this.fertig();
  }

  async vertauschen() {
    const neu = !this.vertauscht;
    await anfrage("PUT", `/behandlungen/${this.id}/kanaele`, neu ? { L: "patient", R: "arzt" } : { L: "arzt", R: "patient" });
    this.vertauscht = neu;
    this.melde();
  }

  async verwerfen() {
    if (this.phase === "laeuft") this.pause();
    await sende(`/behandlungen/${this.id}/abbrechen`, { grund: "Aufnahme verworfen" });
    this.schluss("verworfen");
  }

  fertig() { this.schluss("fertig"); }

  schluss(phase) {
    if (this.phase === "fertig" || this.phase === "verworfen") return;
    this.phase = phase;
    this.mikrofonAus();
    clearInterval(this.waechter);
    navigator.mediaDevices.removeEventListener("devicechange", this.geraetewechsel);
    this.wach?.release().catch(() => {});
    this.verbindung++;
    this.ws?.close();
    this.verbunden = false;
    this.puffer.clear();
    this.beiEnde(this);
  }
}
