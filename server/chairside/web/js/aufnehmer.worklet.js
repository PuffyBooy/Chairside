// Läuft im Audio-Thread: schneidet das Mikrofonsignal in 1-s-Stücke (16 kHz, 2 Kanäle, Int16 verschränkt).
// Bewusst kein Timer im Hauptfenster: So läuft die Aufnahme weiter, wenn das Fenster hinter Softdent liegt.

const RATE = 16000;
const PEGEL_ALLE = 1600;

class Aufnehmer extends AudioWorkletProcessor {
  constructor() {
    super();
    this.laeuft = false;
    this.zuEnde = false;
    this.gesamt = 0;
    this.pcm = new Int16Array(RATE * 2);
    this.n = 0;
    this.mono = true;
    this.pegelZurueck();
    this.port.onmessage = ({ data }) => {
      if (data === "start") this.laeuft = true;
      if (data === "pause") this.laeuft = false;
      if (data === "ende") {
        this.laeuft = false;
        // Der Server braucht mindestens einen Block, sonst lässt sich die Behandlung nicht beenden
        if (this.gesamt === 0 && this.n === 0) this.n = PEGEL_ALLE;
        if (this.n > 0) this.abgeben();
        this.port.postMessage({ typ: "zuEnde" });
        this.zuEnde = true;
      }
    };
  }

  pegelZurueck() {
    this.quadrat = [0, 0];
    this.spitze = 0;
    this.pn = 0;
  }

  abgeben() {
    const stueck = this.pcm.slice(0, this.n * 2);
    this.port.postMessage({ typ: "stueck", pcm: stueck, mono: this.mono }, [stueck.buffer]);
    this.gesamt += this.n;
    this.n = 0;
    this.mono = true;
  }

  process([eingang]) {
    if (this.zuEnde) return false;
    const l = eingang[0];
    if (!l) return true;
    const r = eingang[1] || l;
    if (!this.laeuft) return true;
    for (let i = 0; i < l.length; i++) {
      const a = Math.max(-1, Math.min(1, l[i]));
      const b = Math.max(-1, Math.min(1, r[i]));
      this.pcm[this.n * 2] = a * 32767;
      this.pcm[this.n * 2 + 1] = b * 32767;
      if (Math.abs(a - b) > 1e-4) this.mono = false;
      this.quadrat[0] += a * a;
      this.quadrat[1] += b * b;
      this.spitze = Math.max(this.spitze, Math.abs(a), Math.abs(b));
      if (++this.n === RATE) this.abgeben();
      if (++this.pn === PEGEL_ALLE) {
        const db = this.quadrat.map((q) => 20 * Math.log10(Math.max(Math.sqrt(q / PEGEL_ALLE), 1e-6)));
        this.port.postMessage({ typ: "pegel", links: db[0], rechts: db[1], clip: this.spitze >= 0.999 });
        this.pegelZurueck();
      }
    }
    return true;
  }
}

registerProcessor("aufnehmer", Aufnehmer);
