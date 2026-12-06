import CryptoKit
import XCTest
@testable import ChairsideKern

/// Antworten wie vom Server (Form aus server/chairside/behandlung.py), nur Platzhalterdaten.
enum Beispiel {
    static let behandlung = """
    {"id": "B1", "status": "rueckfragen", "status_seit": "2026-12-06T09:58:00+00:00", "version": 7,
     "patient_id": "P1", "raum_id": "R1", "behandler_id": "U1", "termin_id": null, "dauer_ms": 1680000,
     "offene_rueckfragen": 1, "hinweis": null, "audio_geloescht": false, "inhalte_geloescht": false,
     "unterbrochen": false, "fehlende_bloecke": 0, "aufgenommen_s": 1680.0, "transkribiert_s": 1680.0,
     "asr_fehler": null}
    """

    static let entwurf = """
    {"behandlung_id": "B1", "version": 2, "status": "rueckfragen",
     "inhalt": {"schema_version": "1.0",
       "anlass": {"text": "Platzhalter Anlass", "belege": [{"abschnitt": "a-0001", "zitat": "Platzhalter Zitat"}]},
       "anamnese_aenderungen": [],
       "befunde": [{"zahn_fdi": "36", "flaechen": ["M", "O"], "beschreibung": "Füllung undicht", "belege": []}],
       "therapie": [{"typ": "fuellung", "zahn_fdi": "36", "flaechen": ["M", "O"], "material": "Komposit",
                     "anaesthesie": {"art": "Leitung", "praeparat": "Platzhalter B", "menge": null},
                     "beschreibung": "Füllung erneuert", "belege": []}],
       "aufklaerung": [{"thema": "Füllung", "inhalt": "Empfindlichkeit", "patient_reaktion": null, "belege": []}],
       "folgetermin": null, "nicht_zuordenbar": []},
     "leistungen": [{"id": "L1", "position": "POS-0000", "anzahl": 1, "zahn_fdi": "36", "regel_id": "R-1",
                     "regel_version": 1, "quelle_pfad": "therapie[0]", "status": "vorgeschlagen"}],
     "offene_rueckfragen": 1, "hinweis": null, "kartei_text": "Anlass: Platzhalter"}
    """

    static let rueckfragen = """
    [{"id": "Q1", "nr": 1, "typ": "zahn_unklar", "regel": "V4", "feld": "befunde[0]",
      "frage": "Welcher Zahn?", "zitate": [{"abschnitt": "a-0004", "zitat": "der dahinter", "zeit": "03:12"}],
      "knoepfe": ["37", "38"], "beantwortet": false, "antwort_art": null, "antwort": null}]
    """
}

final class ModelleTests: XCTestCase {
    func testBehandlungDekodieren() throws {
        let b = try JSONCoding.decoder.decode(Behandlung.self, from: Data(Beispiel.behandlung.utf8))
        XCTAssertEqual(b.zustand, .rueckfragen)
        XCTAssertEqual(b.offeneRueckfragen, 1)
        XCTAssertEqual(b.dauerMs, 1_680_000)
        XCTAssertEqual(b.zustand.badge(offeneRueckfragen: b.offeneRueckfragen).text, "1 Rückfrage")
    }

    func testEntwurfDekodieren() throws {
        let e = try JSONCoding.decoder.decode(Entwurf.self, from: Data(Beispiel.entwurf.utf8))
        XCTAssertEqual(e.inhalt.befunde.first?.zahnFdi, "36")
        XCTAssertEqual(e.inhalt.therapie.first?.anaesthesie?.praeparat, "Platzhalter B")
        XCTAssertEqual(e.leistungen.first?.position, "POS-0000")
        XCTAssertNil(e.inhalt.folgetermin)
    }

    func testRueckfragenDekodieren() throws {
        let r = try JSONCoding.decoder.decode([Rueckfrage].self, from: Data(Beispiel.rueckfragen.utf8))
        XCTAssertEqual(r.first?.knoepfe, ["37", "38"])
        XCTAssertEqual(r.first?.zitate.first?.zeit, "03:12")
        XCTAssertTrue(r.first?.erlaubtFreitext ?? false)
    }

    func testAnfrageKodierenSnakeCase() throws {
        struct A: Encodable { let geraetId: String; let geraeteSignatur: String; let entwurfVersion: Int }
        let json = String(decoding: try JSONCoding.encoder.encode(A(geraetId: "G", geraeteSignatur: "S", entwurfVersion: 3)), as: UTF8.self)
        XCTAssertEqual(json, #"{"entwurf_version":3,"geraet_id":"G","geraete_signatur":"S"}"#)
        XCTAssertEqual(String(decoding: try JSONCoding.encoder.encode(["a": AntwortArt.nichtDokumentieren]), as: UTF8.self),
                       #"{"a":"nicht_dokumentieren"}"#)
    }

    func testKopplungAusQR() {
        let qr = #"{"server": "https://praxis-server.local:8443", "code": "ABCD-1234", "ca_sha256": "ab12"}"#
        XCTAssertEqual(KopplungsDaten.ausQR(qr), KopplungsDaten(server: "https://praxis-server.local:8443", code: "ABCD-1234", caSha256: "ab12"))
        XCTAssertNil(KopplungsDaten.ausQR("kein json"))
    }

    func testProblemJSON() {
        let daten = Data(#"{"type": "x", "title": "Bitte neu anmelden", "status": 401, "code": "nicht_angemeldet"}"#.utf8)
        let f = ApiFehler.aus(status: 401, daten: daten)
        XCTAssertEqual(f.code, "nicht_angemeldet")
        XCTAssertTrue(f.heisstAbmelden)
        XCTAssertEqual(ApiFehler.aus(status: 500, daten: Data()).code, "http_500")
    }
}

final class ThemingTests: XCTestCase {
    func testBeispielfarbenSindErlaubt() {
        XCTAssertEqual(Akzent.pruefe(RGB(hex: "#4E7D5B")!), [])
        XCTAssertEqual(Akzent.pruefe(RGB(hex: "#3B63A6")!), [])
    }

    func testRotUndHellAbgelehnt() {
        XCTAssertTrue(Akzent.pruefe(RGB(hex: "#D23B1F")!).contains(.rotOderOrange))
        XCTAssertTrue(Akzent.pruefe(RGB(hex: "#E08A1E")!).contains(.rotOderOrange))
        XCTAssertTrue(Akzent.pruefe(RGB(hex: "#A8D5B0")!).contains { if case .kontrastZuGering = $0 { return true }; return false })
    }

    func testAbleitungNaheAmMockup() {
        let a = Akzent.salbei
        XCTAssertEqual(a.basis.hex, "#4E7D5B")
        XCTAssertLessThan(a.dunkel.leuchtdichte, a.basis.leuchtdichte)
        XCTAssertGreaterThan(a.toenung.leuchtdichte, 0.85)
        XCTAssertEqual(RGB(hex: "ffffff"), .weiss)
        XCTAssertNil(RGB(hex: "#12345"))
    }

    func testUngueltigeFarbeFaelltAufSalbei() {
        XCTAssertEqual(PraxisDarstellung(name: "X", ort: "", akzentHex: "#FF0000").akzent, .salbei)
    }

    func testInitialen() {
        XCTAssertEqual(Initialen.ausPraxisname("Ordination Dr. Beispiel"), "B")
        XCTAssertEqual(Initialen.ausPraxisname("Zahnzentrum Musterstraße"), "ZM")
        XCTAssertEqual(Initialen.ausPersonenname("Dr. Eva Beispiel"), "EB")
        XCTAssertEqual(Initialen.ausPersonenname("Tom Exempel"), "TE")
    }
}

final class SchluesselTests: XCTestCase {
    /// Signaturformat muss zum Server passen: ECDSA P-256 über SHA-256, DER; Schlüssel als SPKI-DER.
    func testSignaturFormat() throws {
        let k = P256.Signing.PrivateKey()
        let nachricht = Nachrichten.anmelden(challenge: "abc")
        XCTAssertEqual(String(decoding: nachricht, as: UTF8.self), "chairside-anmelden|abc")
        let sig = try P256.Signing.ECDSASignature(derRepresentation: k.signature(for: nachricht).derRepresentation)
        XCTAssertTrue(k.publicKey.isValidSignature(sig, for: nachricht))
        XCTAssertEqual(k.publicKey.derRepresentation.count, 91) // SPKI für P-256
    }

    func testFingerabdruck() {
        XCTAssertEqual(sha256Hex(Data("abc".utf8)), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        XCTAssertEqual(normalisiereFingerabdruck("AB:CD ef"), "abcdef")
    }

    func testServerAdresse() throws {
        let fp = String(repeating: "a", count: 64)
        XCTAssertEqual(try Kopplung.serverURL("praxis-server.local:8443", caSha256: fp).absoluteString, "https://praxis-server.local:8443")
        XCTAssertThrowsError(try Kopplung.serverURL("https://praxis-server.local:8443", caSha256: nil))
        XCTAssertThrowsError(try Kopplung.serverURL("http://192.168.1.10:8443", caSha256: nil))
        XCTAssertNoThrow(try Kopplung.serverURL("http://127.0.0.1:8443", caSha256: nil))
    }

    func testApiPfade() {
        let c = ApiClient(basis: URL(string: "https://praxis-server.local:8443")!, caSha256: nil)
        XCTAssertEqual(c.url("/anmelden/kacheln", abfrage: ["geraet_id": "G1"]).absoluteString,
                       "https://praxis-server.local:8443/api/v1/anmelden/kacheln?geraet_id=G1")
    }
}

final class ZeitTests: XCTestCase {
    func testServerformat() throws {
        let d = try XCTUnwrap(Zeit.lies("2026-12-06T08:30:00.000Z"))
        XCTAssertEqual(Zeit.uhrzeit(d), "09:30") // Wien = UTC+1 im Dezember
        XCTAssertEqual(Zeit.datum(d), "06.12.2026")
        XCTAssertNotNil(Zeit.lies("2026-12-06T08:30:00Z"))
        XCTAssertNil(Zeit.lies("gestern"))
    }

    func testKurzUndMinuten() throws {
        let jetzt = try XCTUnwrap(Zeit.lies("2026-12-06T15:00:00.000Z"))
        let gestern = try XCTUnwrap(Zeit.lies("2026-12-05T09:00:00.000Z"))
        XCTAssertEqual(Zeit.kurz(gestern, jetzt: jetzt), "gestern")
        XCTAssertEqual(Zeit.minuten(ms: 1_680_000), "28 Min.")
        XCTAssertNil(Zeit.minuten(ms: nil))
    }
}

final class LiveTests: XCTestCase {
    func testCRC32WieZlib() {
        XCTAssertEqual(CRC32.berechne(Data("123456789".utf8)), 0xCBF4_3926)
    }

    /// Byte-genau wie `baue_block(3, 48000, bytes(range(16)))` in server/chairside/live.py.
    func testBlockWieServer() {
        let block = LiveBlock.baue(seq: 3, startSample: 48000, pcm: Data(0 ..< 16))
        let hex = block.map { String(format: "%02x", $0) }.joined()
        XCTAssertEqual(hex, "435341310300000080bb0000000000000400000088e2cece000102030405060708090a0b0c0d0e0f")
    }

    func testNachrichten() {
        XCTAssertEqual(LiveNachricht.lies(#"{"typ": "hallo", "naechste_seq": 5, "format": "x", "fehlt": [2, 3]}"#),
                       .hallo(naechsteSeq: 5, fehlt: [2, 3]))
        XCTAssertEqual(LiveNachricht.lies(#"{"typ": "ack", "bis_seq": 9}"#), .ack(bisSeq: 9))
        XCTAssertEqual(LiveNachricht.lies(#"{"typ": "pegel", "L": -20.5, "R": -30, "clipping": false, "mono": true}"#),
                       .pegel(links: -20.5, rechts: -30, uebersteuert: false, mono: true))
        XCTAssertEqual(LiveNachricht.lies(#"{"typ": "fehlt", "seq": [1]}"#), .fehlt([1]))
        XCTAssertEqual(LiveNachricht.lies(#"{"typ": "gestoppt"}"#), .gestoppt)
        XCTAssertNil(LiveNachricht.lies("kaputt"))
    }
}

final class BearbeitenTests: XCTestCase {
    func testFelderUndPatch() throws {
        let e = try JSONCoding.decoder.decode(Entwurf.self, from: Data(Beispiel.entwurf.utf8))
        let felder = e.inhalt.bearbeitbareFelder
        XCTAssertEqual(felder.map(\.pfad), ["/anlass/text", "/befunde/0/beschreibung", "/therapie/0/beschreibung", "/aufklaerung/0/inhalt"])
        XCTAssertEqual(felder[1].titel, "Befund 36 MO")
        XCTAssertEqual(felder[1].patch(neuerText: "neu"), [["op": "replace", "path": "/befunde/0/beschreibung", "value": "neu"]])
    }

    func testIchMitEinstellungen() throws {
        let json = #"{"benutzer_id": "U1", "kuerzel": "DR-A", "anzeigename": "Dr. Platzhalter A", "rollen": ["arzt"], "geraet_id": "G1", "geraet_typ": "ipad", "raum_id": "R1", "methode": "pin", "einstellungen": {"nach_aufnahme": "spaeter"}}"#
        let ich = try JSONCoding.decoder.decode(Ich.self, from: Data(json.utf8))
        XCTAssertEqual(ich.nachAufnahme, .spaeter)
        let ohne = json.replacingOccurrences(of: #", "einstellungen": {"nach_aufnahme": "spaeter"}"#, with: "")
        XCTAssertEqual(try JSONCoding.decoder.decode(Ich.self, from: Data(ohne.utf8)).nachAufnahme, .sofort)
    }
}
