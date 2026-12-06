import Foundation

/// Blockformat der Live-Aufnahme (server/chairside/live.py), 1 s = 16 000 Samples:
///
///     Offset  Länge  Inhalt
///     0       4      Magic "CSA1"
///     4       4      seq            uint32 LE, ab 0
///     8       8      start_sample   uint64 LE, Sample-Index ab Aufnahmestart
///     16      4      samples        uint32 LE
///     20      4      crc32          über die Nutzdaten
///     24      n      PCM s16le, 16 kHz, interleaved L/R (n = samples * 4)
public enum LiveBlock {
    public static let rate = 16_000
    public static let kanaele = 2
    public static let bytesProSample = 2 * kanaele
    public static let kopfLaenge = 24

    public static func baue(seq: UInt32, startSample: UInt64, pcm: Data) -> Data {
        var d = Data(capacity: kopfLaenge + pcm.count)
        d.append(contentsOf: Array("CSA1".utf8))
        d.anhaengen(seq)
        d.anhaengen(startSample)
        d.anhaengen(UInt32(pcm.count / bytesProSample))
        d.anhaengen(CRC32.berechne(pcm))
        d.append(pcm)
        return d
    }
}

private extension Data {
    mutating func anhaengen<T: FixedWidthInteger>(_ wert: T) {
        var le = wert.littleEndian
        Swift.withUnsafeBytes(of: &le) { append(contentsOf: $0) }
    }
}

/// CRC-32 (IEEE, wie zlib.crc32 in Python).
public enum CRC32 {
    private static let tabelle: [UInt32] = (0 ..< 256).map { i -> UInt32 in
        var c = UInt32(i)
        for _ in 0 ..< 8 { c = (c & 1) != 0 ? 0xEDB8_8320 ^ (c >> 1) : c >> 1 }
        return c
    }

    public static func berechne(_ daten: Data) -> UInt32 {
        var crc: UInt32 = 0xFFFF_FFFF
        for byte in daten {
            crc = tabelle[Int((crc ^ UInt32(byte)) & 0xFF)] ^ (crc >> 8)
        }
        return crc ^ 0xFFFF_FFFF
    }
}

/// Nachrichten des Servers auf `/ws/aufnahme/{id}` (JSON).
public enum LiveNachricht: Equatable, Sendable {
    case hallo(naechsteSeq: Int, fehlt: [Int])
    case ack(bisSeq: Int)
    case pegel(links: Double, rechts: Double, uebersteuert: Bool, mono: Bool)
    case fehler(code: String, seq: Int?)
    case fehlt([Int])
    case gestoppt
    case pong
    case unbekannt(String)

    public static func lies(_ text: String) -> LiveNachricht? {
        guard let d = text.data(using: .utf8),
              let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
              let typ = j["typ"] as? String
        else { return nil }
        func zahl(_ k: String) -> Int? { (j[k] as? NSNumber)?.intValue }
        func zahlen(_ k: String) -> [Int] { (j[k] as? [NSNumber])?.map(\.intValue) ?? [] }
        switch typ {
        case "hallo": return .hallo(naechsteSeq: zahl("naechste_seq") ?? 0, fehlt: zahlen("fehlt"))
        case "ack": return .ack(bisSeq: zahl("bis_seq") ?? -1)
        case "pegel":
            return .pegel(links: (j["L"] as? NSNumber)?.doubleValue ?? -120, rechts: (j["R"] as? NSNumber)?.doubleValue ?? -120,
                          uebersteuert: j["clipping"] as? Bool ?? false, mono: j["mono"] as? Bool ?? false)
        case "fehler": return .fehler(code: j["code"] as? String ?? "?", seq: zahl("seq"))
        case "fehlt": return .fehlt(zahlen("seq"))
        case "gestoppt": return .gestoppt
        case "pong": return .pong
        default: return .unbekannt(typ)
        }
    }
}
