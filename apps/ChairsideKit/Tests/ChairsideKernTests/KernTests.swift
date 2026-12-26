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

    /// Schema 1.1: Kurzfassung, Aufklärungsprotokoll, Aufgaben (Platzhalterbeträge).
    static let entwurf11 = """
    {"behandlung_id": "B2", "version": 1, "status": "bereit",
     "inhalt": {"schema_version": "1.1",
       "kurzfassung": {"text": "Zahn 47 stark zerstört. Patientin überlegt noch.", "belege": [{"abschnitt": "a-0001", "zitat": "Platzhalter Zitat"}]},
       "anlass": null, "anamnese_aenderungen": [], "befunde": [], "therapie": [],
       "aufklaerung": [{"thema": "Versorgung 47", "inhalt": "Krone oder Füllung",
         "risiken": [{"text": "Empfindlichkeit", "belege": []}],
         "alternativen": [{"text": "große Füllung", "belege": []}],
         "kosten": [{"text": "Krone etwa 850 Euro", "belege": []}],
         "fragen": [{"frage": "Wie lange hält das?", "antwort": null, "belege": []}],
         "zustimmung": {"ergebnis": "bedenkzeit", "belege": []}, "belege": []}],
       "folgetermin": {"wann": "in 2 Wochen", "zweck": null, "belege": []},
       "aufgaben": [{"art": "kostenvoranschlag", "text": "Kostenvoranschlag Krone", "frist": null, "belege": []},
                    {"art": "termin", "text": "Termin vereinbaren", "frist": "in 2 Wochen", "belege": []}],
       "nicht_zuordenbar": []},
     "leistungen": [], "offene_rueckfragen": 0, "hinweis": null, "kartei_text": "Kurzfassung: Platzhalter"}
    """

    /// Fachversion Urologie (Form wie beispiele/urologie-01.modellantwort.json)
    static let entwurfUrologie = """
    {"behandlung_id": "B3", "version": 1, "status": "bereit",
     "inhalt": {"schema_version": "1.1", "fach": "urologie", "kurzfassung": null, "anlass": null,
       "anamnese_aenderungen": [{"art": "beschwerden", "text": "kein Blut im Harn", "belege": []}],
       "befunde": [{"untersuchung": "ultraschall", "organ": "niere", "seite": "links", "beschreibung": "Stein",
                    "messwerte": [{"name": "Durchmesser", "wert": "6", "einheit": "mm"}], "belege": []},
                   {"untersuchung": "sonstiges", "organ": null, "seite": null, "beschreibung": "unauffällig",
                    "messwerte": [], "belege": []}],
       "diagnosen": [{"text": "Platzhalter Diagnose", "seite": null, "sicherheit": "verdacht", "belege": []}],
       "therapie": [{"typ": "medikament", "organ": null, "seite": null,
                     "medikament": {"name": "Platzhalter B", "dosierung": "einmal täglich", "dauer": null, "aktion": "geaendert"},
                     "beschreibung": "Medikament verordnet", "belege": []}],
       "aufklaerung": [], "folgetermin": null, "aufgaben": [], "nicht_zuordenbar": []},
     "leistungen": [], "offene_rueckfragen": 0, "hinweis": null, "kartei_text": "Platzhalter"}
    """

    static let aufgaben = """
    [{"id": "A1", "behandlung_id": "B2", "art": "termin", "text": "Termin vereinbaren", "frist": "in drei, vier Wochen",
      "termin_von": "2027-02-01", "termin_bis": "2027-02-08", "status": "offen", "erledigt_am": null,
      "erledigt_von_kuerzel": null, "patient": {"id": "P1", "externe_id": "POS-0000", "anzeigename": "Platzhalter A"},
      "behandler_kuerzel": "DR-A", "datum": "2027-01-11", "erstellt_am": "2027-01-11T09:00:00.000Z"}]
    """

    static let tagesplan = """
    [{"termin_id": "T1", "beginn": "2027-01-25T08:00:00.000Z", "ende": "2027-01-25T08:30:00.000Z", "titel": "Kontrolle",
      "behandler_id": "U1", "behandler_kuerzel": "DR-A",
      "patient": {"id": "P1", "externe_id": "POS-0000", "anzeigename": "Platzhalter A", "geburtsjahr": null, "einwilligung": null},
      "behandlung": null,
      "letzte_kurzfassung": {"datum": "2027-01-11", "text": "Zahn 47 stark zerstört.", "behandler_kuerzel": "DR-A", "behandlung_id": "B2"}}]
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

    func testZahnAngenommen() throws {
        let json = Beispiel.entwurf.replacingOccurrences(
            of: #""beschreibung": "Füllung undicht", "belege": []}]"#,
            with: #""beschreibung": "Füllung undicht", "belege": []}, {"zahn_fdi": "35", "flaechen": [], "beschreibung": "Verfärbung", "belege": [], "zahn_angenommen": true}]"#)
        let e = try JSONCoding.decoder.decode(Entwurf.self, from: Data(json.utf8))
        XCTAssertNil(e.inhalt.befunde[0].zahnAngenommen)
        XCTAssertEqual(e.inhalt.zahnAnnahmen, [ZahnAnnahme(pfad: "/befunde/1", zahn: "35")])
        let a = e.inhalt.zahnAnnahmen[0]
        XCTAssertEqual(a.patchBestaetigen(), [["op": "remove", "path": "/befunde/1/zahn_angenommen"]])
        XCTAssertEqual(a.patch(neuerZahn: "34"), [["op": "replace", "path": "/befunde/1/zahn_fdi", "value": "34"],
                                                   ["op": "remove", "path": "/befunde/1/zahn_angenommen"]])
        XCTAssertTrue(ZahnAnnahme.gueltig("85"))
        XCTAssertFalse(ZahnAnnahme.gueltig("19"))
        XCTAssertFalse(ZahnAnnahme.gueltig("3"))
    }

    func testEntwurf10HatLeereNeueFelder() throws {
        let e = try JSONCoding.decoder.decode(Entwurf.self, from: Data(Beispiel.entwurf.utf8))
        XCTAssertNil(e.inhalt.kurzfassung)
        XCTAssertEqual(e.inhalt.aufgaben, [])
        XCTAssertEqual(e.inhalt.aufklaerung.first?.risiken, [])
        XCTAssertNil(e.inhalt.aufklaerung.first?.zustimmung)
    }

    func testEntwurf11Dekodieren() throws {
        let e = try JSONCoding.decoder.decode(Entwurf.self, from: Data(Beispiel.entwurf11.utf8))
        XCTAssertEqual(e.inhalt.kurzfassung?.text, "Zahn 47 stark zerstört. Patientin überlegt noch.")
        let a = try XCTUnwrap(e.inhalt.aufklaerung.first)
        XCTAssertEqual(a.kosten.first?.text, "Krone etwa 850 Euro")
        XCTAssertNil(a.fragen.first?.antwort)
        XCTAssertEqual(a.zustimmung?.text, "Bedenkzeit erbeten")
        XCTAssertEqual(e.inhalt.aufgaben.map(\.art), ["kostenvoranschlag", "termin"])
        // Bearbeitbare Felder zeigen auf die richtigen JSON-Pointer
        let pfade = e.inhalt.bearbeitbareFelder.map(\.pfad)
        XCTAssertEqual(pfade.first, "/kurzfassung/text")
        XCTAssertTrue(pfade.contains("/aufklaerung/0/kosten/0/text"))
        XCTAssertTrue(pfade.contains("/aufklaerung/0/fragen/0/antwort"))
        XCTAssertTrue(pfade.contains("/aufgaben/1/text"))
    }

    func testAufgabenUndTagesplan() throws {
        let a = try XCTUnwrap(JSONCoding.decoder.decode([Aufgabe].self, from: Data(Beispiel.aufgaben.utf8)).first)
        XCTAssertEqual(a.artText, "Termin")
        XCTAssertFalse(a.erledigt)
        XCTAssertEqual(a.patient.name, "Platzhalter A")
        XCTAssertEqual(Zeit.zeitraum(von: a.terminVon, bis: a.terminBis), "01.02.–08.02.2027")
        XCTAssertEqual(Zeit.zeitraum(von: "2027-01-25", bis: "2027-01-25"), "25.01.2027")
        XCTAssertNil(Zeit.zeitraum(von: nil, bis: nil))
        let t = try XCTUnwrap(JSONCoding.decoder.decode([TagesplanEintrag].self, from: Data(Beispiel.tagesplan.utf8)).first)
        XCTAssertEqual(t.letzteKurzfassung?.datum, "2027-01-11")
        XCTAssertEqual(Zeit.tag("2027-01-11"), "11.01.2027")
    }

    func testUrologieDekodieren() throws {
        let e = try JSONCoding.decoder.decode(Entwurf.self, from: Data(Beispiel.entwurfUrologie.utf8)).inhalt
        XCTAssertEqual(e.fach, .urologie)
        XCTAssertEqual(e.befunde.map { $0.ort(ohneZahn: "Zahn ?") }, ["Ultraschall Niere links", ""])
        XCTAssertEqual(e.befunde[0].messwerte.first?.text, "Durchmesser 6 mm")
        XCTAssertEqual(e.diagnosen.first?.anzeigeText, "Verdacht auf Platzhalter Diagnose")
        XCTAssertEqual(e.therapie.first?.ort(e.fach, ohneZahn: "Zahn ?"), "")
        XCTAssertEqual(e.therapie.first?.medikament?.text, "Platzhalter B einmal täglich (geändert)")
        let felder = e.bearbeitbareFelder
        XCTAssertEqual(felder.map(\.titel), ["Beschwerden", "Befund Ultraschall Niere links", "Durchmesser", "Befund",
                                             "Diagnose", "Therapie"])
        XCTAssertEqual(felder[2].patch(neuerText: "7"), [["op": "replace", "path": "/befunde/0/messwerte/0/wert", "value": "7"]])
        XCTAssertEqual(felder[4].pfad, "/diagnosen/0/text")
    }

    func testFachStandardIstZahnmedizin() throws {
        let e = try JSONCoding.decoder.decode(Entwurf.self, from: Data(Beispiel.entwurf.utf8)).inhalt
        XCTAssertEqual(e.fach, .zahnmedizin)
        XCTAssertEqual(e.befunde.first?.ort(ohneZahn: "?"), "36 MO")
        XCTAssertEqual(e.diagnosen, [])
        let alt = try JSONCoding.decoder.decode(SystemKurz.self, from: Data(#"{"version": "1"}"#.utf8))
        XCTAssertEqual(alt.fachversion, .zahnmedizin)
        XCTAssertEqual(Benutzer.rollenName("arzt", alt.fachversion), "Zahnärzt:in")
        let neu = try JSONCoding.decoder.decode(SystemKurz.self, from: Data(#"{"version": "1", "fach": "urologie"}"#.utf8))
        XCTAssertEqual(Benutzer.rollenName("arzt", neu.fachversion), "Ärzt:in")
        XCTAssertTrue(neu.fachversion.termindauern.contains(neu.fachversion.standarddauer))
    }

    func testUrologieRueckfragen() throws {
        func frage(_ typ: String, _ knoepfe: String) throws -> Rueckfrage {
            let json = #"{"id": "Q", "nr": 1, "typ": "\#(typ)", "regel": null, "feld": "befunde[0]", "frage": "Platzhalter", "#
                + #""zitate": [], "knoepfe": \#(knoepfe), "beantwortet": false, "antwort_art": null, "antwort": null}"#
            return try JSONCoding.decoder.decode(Rueckfrage.self, from: Data(json.utf8))
        }
        let seite = try frage("seite_unklar", #"["links", "rechts"]"#)
        XCTAssertEqual(seite.knoepfe.map(seite.knopfTitel), ["Links", "Rechts"])
        XCTAssertEqual(seite.bestaetigenTitel, "Ohne Seitenangabe")
        let wert = try frage("wert_unklar", #"["4,8"]"#)
        XCTAssertTrue(wert.erlaubtFreitext)
        XCTAssertEqual(wert.freitextBeschriftung, "Anderer Wert")
        let diagnose = try frage("diagnose_unklar", #"["verdacht", "zustand_nach"]"#)
        XCTAssertEqual(diagnose.knoepfe.map(diagnose.knopfTitel), ["Verdacht", "Zustand nach"])
    }

    func testZustimmungsKnoepfe() throws {
        let json = """
        [{"id": "Q2", "nr": 1, "typ": "zustimmung_unklar", "regel": "V16", "feld": "aufklaerung[0].zustimmung",
          "frage": "Platzhalter", "zitate": [], "knoepfe": ["zugestimmt", "abgelehnt", "bedenkzeit"],
          "beantwortet": false, "antwort_art": null, "antwort": null}]
        """
        let r = try XCTUnwrap(JSONCoding.decoder.decode([Rueckfrage].self, from: Data(json.utf8)).first)
        XCTAssertEqual(r.knoepfe.map(r.knopfTitel), ["Zugestimmt", "Abgelehnt", "Bedenkzeit erbeten"])
        XCTAssertFalse(r.erlaubtFreitext)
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

    func testKopplungscodeJSON() throws {
        let antwort = #"{"code": "ABCDEFGHJK", "laeuft_ab": "2026-12-21T08:40:00.000Z", "qr": {"server": "https://mac.local:8443", "code": "ABCDEFGHJK", "ca_sha256": "ab12"}}"#
        let k = try JSONCoding.decoder.decode(Kopplungscode.self, from: Data(antwort.utf8))
        XCTAssertEqual(KopplungsDaten.ausQR(k.json()), KopplungsDaten(server: "https://mac.local:8443", code: "ABCDEFGHJK", caSha256: "ab12"))
        XCTAssertEqual(KopplungsDaten.ausQR(k.json(server: "https://localhost:8443"))?.server, "https://localhost:8443")
    }

    func testZeitFuerApi() {
        // 21.12.2026 23:30 in Wien = 22:30 UTC: Kalendertag bleibt der 21.
        let d = Zeit.lies("2026-12-21T22:30:00Z")!
        XCTAssertEqual(Zeit.isoTag(d), "2026-12-21")
        XCTAssertEqual(Zeit.iso(d), "2026-12-21T22:30:00Z")
        XCTAssertEqual(Zeit.uhrzeit(Zeit.naechsteViertelstunde(Zeit.lies("2026-12-21T08:31:20Z")!)), "09:45")
        XCTAssertEqual(Zeit.uhrzeit(Zeit.naechsteViertelstunde(Zeit.lies("2026-12-21T08:45:00Z")!)), "09:45")
        XCTAssertEqual(Zeit.isoTag(Zeit.tag(d, plus: 1)), "2026-12-22")
    }

    func testBehandlungOhneErstelltAm() throws {
        let alt = #"{"id": "B", "status": "bereit", "status_seit": "x", "version": 1, "patient_id": "P", "raum_id": "R", "behandler_id": "A", "offene_rueckfragen": 0, "audio_geloescht": false, "inhalte_geloescht": false}"#
        XCTAssertNil(try JSONCoding.decoder.decode(Behandlung.self, from: Data(alt.utf8)).erstelltAm)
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

final class TagesrasterTests: XCTestCase {
    private typealias Block = Tagesraster.Block

    func testStunden() {
        XCTAssertEqual(Tagesraster(bloecke: []).vonStunde, 8)
        XCTAssertEqual(Tagesraster(bloecke: []).bisStunde, 18)
        let r = Tagesraster(bloecke: [Block(id: "a", von: 450, bis: 480), Block(id: "b", von: 1080, bis: 1110)])
        XCTAssertEqual(r.vonStunde, 7)
        XCTAssertEqual(r.bisStunde, 19)
    }

    func testMinuteInWienerZeit() throws {
        XCTAssertEqual(Zeit.minuteDesTages(try XCTUnwrap(Zeit.lies("2026-12-06T08:30:00Z"))), 570)
        XCTAssertEqual(Zeit.minuteDesTages(try XCTUnwrap(Zeit.lies("2026-07-06T07:30:00Z"))), 570) // Sommerzeit
    }

    func testBeruehrendeTermineBleibenInEinerSpur() {
        let v = Tagesraster.verteilt([Block(id: "b", von: 540, bis: 570), Block(id: "a", von: 510, bis: 540)])
        XCTAssertEqual(v.map(\.id), ["a", "b"])
        XCTAssertEqual(v.map(\.spuren), [1, 1])
    }

    func testUeberschneidungStehtNebeneinander() {
        let v = Tagesraster.verteilt([Block(id: "a", von: 540, bis: 600), Block(id: "b", von: 570, bis: 630),
                                      Block(id: "c", von: 600, bis: 660), Block(id: "d", von: 700, bis: 730)])
        XCTAssertEqual(v.map(\.spur), [0, 1, 0, 0])
        XCTAssertEqual(v.map(\.spuren), [2, 2, 2, 1])
    }

    func testPfeiltasten() {
        XCTAssertEqual(Nachbar.id(in: ["a", "b"], von: "a", schritt: 1), "b")
        XCTAssertEqual(Nachbar.id(in: ["a", "b"], von: "b", schritt: 1), "b")
        XCTAssertEqual(Nachbar.id(in: ["a", "b"], von: nil, schritt: 1), "a")
        XCTAssertNil(Nachbar.id(in: [], von: "a", schritt: 1))
    }
}
