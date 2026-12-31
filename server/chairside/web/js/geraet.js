// Dieser PC als gekoppeltes Gerät: P-256-Schlüssel in IndexedDB. Der private Teil ist nicht exportierbar,
// die Seite kann damit nur signieren.
import { sende, sitzung } from "./api.js";
import { base64, derAusRoh } from "./block.js";

function db() {
  return new Promise((ok, fehler) => {
    const a = indexedDB.open("chairside", 1);
    a.onupgradeneeded = () => a.result.createObjectStore("geraet");
    a.onsuccess = () => ok(a.result);
    a.onerror = () => fehler(a.error);
  });
}

async function speicher(modus, tun) {
  const d = await db();
  try {
    return await new Promise((ok, fehler) => {
      const t = d.transaction("geraet", modus);
      const r = tun(t.objectStore("geraet"));
      t.oncomplete = () => ok(r.result);
      t.onerror = () => fehler(t.error);
    });
  } finally {
    d.close();
  }
}

export const laden = () => speicher("readonly", (s) => s.get("dieses"));
export const vergessen = () => speicher("readwrite", (s) => s.delete("dieses"));

export async function koppeln(code) {
  const paar = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]);
  const spki = new Uint8Array(await crypto.subtle.exportKey("spki", paar.publicKey));
  const g = await sende("/geraete/koppeln", { code, public_key: base64(spki) });
  const geraet = { id: g.geraet_id, raumId: g.raum_id, name: g.name, schluessel: paar.privateKey };
  await speicher("readwrite", (s) => s.put(geraet, "dieses"));
  // Ohne Zusage darf der Browser den Speicher bei Platzmangel leeren; dann müsste neu gekoppelt werden
  await navigator.storage?.persist?.().catch(() => false);
  return geraet;
}

export async function anmelden(geraet, kuerzel, pin) {
  const { challenge } = await sende("/anmelden/challenge", { geraet_id: geraet.id });
  const roh = await crypto.subtle.sign(
    { name: "ECDSA", hash: "SHA-256" }, geraet.schluessel, new TextEncoder().encode(`chairside-anmelden|${challenge}`),
  );
  const a = await sende("/anmelden/pin", {
    geraet_id: geraet.id, kuerzel, pin, challenge, geraete_signatur: base64(derAusRoh(new Uint8Array(roh))),
  });
  sitzung.token = a.token;
  return a;
}
