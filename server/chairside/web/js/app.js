import { zeichne } from "./ansicht.js";
import { leisteAuto, leisteZeichnen, leisteZeigen } from "./leiste.js";
import { beobachte, start, z } from "./modell.js";
import { tastenAn } from "./tasten.js";

beobachte(zeichne);
beobachte(leisteZeichnen);
tastenAn(document, { vorStart: () => leisteAuto.get() && leisteZeigen() });

// Neu laden würde den noch nicht übertragenen Rest der Aufnahme verlieren
window.addEventListener("beforeunload", (e) => { if (z.aufnahme) e.preventDefault(); });

start();
