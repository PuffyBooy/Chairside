// Eine Taste für Start und Stopp: Leertaste eine Sekunde halten. Kurzes Antippen tut absichtlich nichts,
// weil die Tastatur unter der Folie auch gewischt und desinfiziert wird.
import { aufnahmeStarten, bedient, beenden, gewaehlt, moeglich, naechster, z } from "./modell.js";

export const HALTEN_MS = 1000;

const gesperrt = (doc, ziel) => doc.querySelector("dialog[open]") || ziel.closest?.("input, textarea, select, summary, a");

/** Was die Leertaste gerade tun würde; `null`, wenn nichts. */
function aktion(doc, inLeiste) {
  if (z.aufnahme) return ["laeuft", "pausiert"].includes(z.aufnahme.phase) ? beenden : null;
  if (z.beschaeftigt) return null;
  const t = z.schritt === "plan" && (inLeiste ? naechster() : gewaehlt());
  return t && moeglich(t) === "aufnehmen" ? () => aufnahmeStarten(t) : null;
}

/** `vorStart` läuft noch in der Tastenbedienung (die Leiste braucht eine Nutzeraktion zum Öffnen). */
export function tastenAn(doc, { inLeiste = false, vorStart = () => {} } = {}) {
  let uhr = null;
  const los = () => { clearTimeout(uhr); uhr = null; doc.documentElement.classList.remove("haelt"); };
  doc.addEventListener("keydown", (e) => {
    bedient();
    if (e.code !== "Space" || gesperrt(doc, e.target)) return;
    // Mit Tab angesteuerte Knöpfe behalten ihre normale Leertaste
    if (e.target.matches?.("button:focus-visible") && !e.target.hasAttribute("data-haupt")) return;
    e.preventDefault();
    if (e.repeat || uhr || !aktion(doc, inLeiste)) return;
    doc.documentElement.classList.add("haelt");
    uhr = setTimeout(() => {
      los();
      const f = aktion(doc, inLeiste);
      if (!f) return;
      if (!z.aufnahme) vorStart();
      f();
    }, HALTEN_MS);
  });
  doc.addEventListener("keyup", (e) => {
    if (e.code !== "Space") return;
    if (uhr || e.target.hasAttribute?.("data-haupt")) e.preventDefault();
    los();
  });
  doc.defaultView.addEventListener("blur", los);
  doc.addEventListener("pointerdown", bedient);
  doc.addEventListener("wheel", bedient, { passive: true });
}
