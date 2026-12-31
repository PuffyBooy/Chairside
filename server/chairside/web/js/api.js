// REST-Aufrufe an den Praxisserver (gleiche Adresse wie diese Seite).

export class ApiFehler extends Error {
  constructor(status, code, titel) {
    super(titel);
    this.status = status;
    this.code = code;
  }
}

export const sitzung = { token: null, beiAblauf: () => {} };

export async function anfrage(methode, pfad, json, { kopf = {}, einmalig = false, roh = false } = {}) {
  const h = { ...kopf };
  const token = sitzung.token;
  if (token) h.Authorization = `Bearer ${token}`;
  if (json !== undefined) h["Content-Type"] = "application/json";
  if (einmalig) h["Idempotency-Key"] = crypto.randomUUID();
  let a;
  try {
    a = await fetch(`/api/v1${pfad}`, {
      method: methode, headers: h, body: json === undefined ? undefined : JSON.stringify(json), cache: "no-store",
    });
  } catch {
    throw new ApiFehler(0, "keine_verbindung", "Der Chairside-Server antwortet nicht. Netzwerk prüfen, dann noch einmal versuchen.");
  }
  if (!a.ok) {
    const f = await a.json().catch(() => ({}));
    const titel = f.title || (a.status === 422 ? "Die Eingabe passt nicht." : `Serverfehler (${a.status})`);
    if (a.status === 401 && token && token === sitzung.token && f.code === "nicht_angemeldet") sitzung.beiAblauf();
    throw new ApiFehler(a.status, f.code || "", titel);
  }
  return roh ? a.blob() : a.json();
}

export const hole = (pfad, o) => anfrage("GET", pfad, undefined, o);
export const sende = (pfad, json, o) => anfrage("POST", pfad, json, o);

export const wsAdresse = (pfad) => `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}${pfad}`;
