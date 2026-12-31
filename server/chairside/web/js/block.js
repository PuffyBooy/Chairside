// Reine Funktionen ohne Browser-Abhängigkeit (Test: server/tests/test_weboberflaeche.py).

export const RATE = 16000;
const KOPF = 24;

const CRC = new Uint32Array(256).map((_, n) => {
  let c = n;
  for (let i = 0; i < 8; i++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});

export function crc32(bytes) {
  let c = 0xffffffff;
  for (let i = 0; i < bytes.length; i++) c = CRC[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

/** Block wie in server/chairside/live.py: Kopf (Little Endian) + PCM s16le, 2 Kanäle verschränkt. */
export function baueBlock(seq, startSample, pcm) {
  const daten = new Uint8Array(pcm.buffer, pcm.byteOffset, pcm.byteLength);
  const block = new Uint8Array(KOPF + daten.length);
  const v = new DataView(block.buffer);
  block.set([0x43, 0x53, 0x41, 0x31]); // "CSA1"
  v.setUint32(4, seq, true);
  v.setBigUint64(8, BigInt(startSample), true);
  v.setUint32(16, daten.length / 4, true);
  v.setUint32(20, crc32(daten), true);
  block.set(daten, KOPF);
  return block;
}

/** WebCrypto liefert r||s (64 Byte), der Server erwartet DER wie von CryptoKit. */
export function derAusRoh(roh) {
  const zahl = (teil) => {
    let i = 0;
    while (i < teil.length - 1 && teil[i] === 0) i++;
    const kurz = [...teil.slice(i)];
    if (kurz[0] & 0x80) kurz.unshift(0);
    return [0x02, kurz.length, ...kurz];
  };
  const inhalt = [...zahl(roh.slice(0, 32)), ...zahl(roh.slice(32))];
  return new Uint8Array([0x30, inhalt.length, ...inhalt]);
}

export const base64 = (bytes) => btoa(String.fromCharCode(...bytes));

/** Kopplungscode aus Eingabe: nur der Code, der ganze Link oder das Kopplungs-JSON der Mac-App. */
export function kopplungscode(text) {
  const t = text.trim();
  if (t.startsWith("{")) {
    try { return String(JSON.parse(t).code || "").toUpperCase(); } catch { return ""; }
  }
  const m = /#code=([A-Za-z0-9]+)/.exec(t);
  return (m ? m[1] : t).replace(/[\s-]/g, "").toUpperCase();
}
