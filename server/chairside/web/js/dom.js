// Kleiner Baukasten für Elemente. Text geht immer als Text hinein, nie als HTML.

export function h(marke, eigenschaften = {}, ...kinder) {
  const [name, ...klassen] = marke.split(".");
  const el = document.createElement(name || "div");
  if (klassen.length) el.className = klassen.join(" ");
  for (const [k, w] of Object.entries(eigenschaften)) {
    if (w === undefined || w === null || w === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), w);
    else if (k === "value") el.value = w;
    else el.setAttribute(k, w === true ? "" : w);
  }
  el.append(...kinder.flat(3).filter((x) => x !== null && x !== undefined && x !== false && x !== ""));
  return el;
}

// Lucide (ISC-Lizenz), Strichstärke wie in demo/
const PFADE = {
  mikro: "M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3ZM19 10v2a7 7 0 0 1-14 0v-2M12 19v3",
  stopp: "M7 5h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Z",
  pause: "M8 5v14M16 5v14",
  weiter: "M7 4v16l13-8Z",
  zurueck: "m15 18-6-6 6-6",
  vor: "m9 18 6-6-6-6",
  frage: "M12 8v5M12 16.5v.01M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Z",
  haken: "M20 6 9 17l-5-5",
  kopie: "M10 8h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H10a2 2 0 0 1-2-2V10a2 2 0 0 1 2-2ZM4 16a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2",
  schloss: "M5 11h14a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2ZM7 11V7a5 5 0 0 1 10 0v4",
  ton: "M11 5 6 9H2v6h4l5 4V5ZM15.5 8.5a5 5 0 0 1 0 7",
  tausch: "m16 3 4 4-4 4M20 7H4M8 21l-4-4 4-4M4 17h16",
  leiste: "M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2ZM12 13h7v4h-7Z",
  regler: "M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6",
};

export function symbol(name) {
  const ns = "http://www.w3.org/2000/svg";
  const s = document.createElementNS(ns, "svg");
  s.setAttribute("viewBox", "0 0 24 24");
  s.setAttribute("class", "ico");
  s.setAttribute("aria-hidden", "true");
  const p = document.createElementNS(ns, "path");
  p.setAttribute("d", PFADE[name]);
  s.append(p);
  return s;
}

export const knopf = (art, text, onclick, { ico, ...rest } = {}) =>
  h(`button.knopf${art ? "." + art : ""}`, { type: "button", onclick, ...rest }, ico && symbol(ico), text);

export const badge = (art, text) => h(`span.badge.${art}`, {}, text);

export const uhrzeit = (iso) =>
  new Date(iso).toLocaleTimeString("de-AT", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Vienna" });

export const dauer = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
