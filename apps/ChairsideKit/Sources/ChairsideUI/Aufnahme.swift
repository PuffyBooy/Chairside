import AVFoundation
import ChairsideKern
import Foundation
import Observation

/// Live-Aufnahme im Behandlungsraum (iPad oder iMac), Protokoll in docs/live-aufnahme.md.
///
/// - Das Mikrofon (DJI Mic 2: Empfänger per USB-C, Stereo, je Sender ein Kanal) wird auf 16 kHz, 2 Kanäle, 16 Bit gebracht.
/// - Jede Sekunde geht ein Block an den Server. Ein Block bleibt im Speicher, bis der Server ihn bestätigt (`ack`).
/// - Bricht das WLAN ab, nimmt die App weiter auf und schickt nach dem Wiederverbinden alles nach (`hallo`).
/// - Beim Stopp meldet der Server fehlende Blöcke (`fehlt`), die App schickt sie nach, erst dann ist die Aufnahme zu Ende.
/// - Pause hält das Mikrofon an (es wird nichts aufgenommen). Nach 45 min Pause stoppt der Server von selbst.
@MainActor
@Observable
public final class AufnahmeModell: Identifiable {
    public enum Phase: Equatable {
        /// Noch nicht gestartet
        case bereit
        case laeuft
        case pausiert
        /// Stopp gedrückt, der Rest geht noch an den Server
        case beendet
        /// Der Server hat den Stopp bestätigt
        case fertig
        /// Verworfen (Audio gelöscht)
        case verworfen
    }

    public let id: String
    public let behandlerId: String
    public var kontext: EintragModell.Kontext
    private let api: ApiClient
    private let token: String

    public private(set) var phase: Phase = .bereit
    /// Aufgenommene Zeit in Sekunden (ohne Pausen)
    public private(set) var sekunden: Double = 0
    /// Pegel in dBFS (−120 … 0) je Kanal
    public private(set) var pegelLinks: Double = -120
    public private(set) var pegelRechts: Double = -120
    public private(set) var uebersteuert = false
    /// Beide Kanäle gleich: ein Sender fehlt oder der Empfänger liefert nur Mono.
    public private(set) var mono = false
    public private(set) var verbunden = false
    /// Blöcke, die der Server noch nicht bestätigt hat (1 Block = 1 s)
    public private(set) var offeneBloecke = 0
    /// Nach dem Stopp kommt keine Bestätigung: Angebot, über den Server zu beenden.
    public private(set) var stoppHaengt = false
    public private(set) var eingang = ""
    public private(set) var aktionLaeuft = false
    public var fehler: String?

    /// Wird einmal aufgerufen, wenn die Aufnahme fertig oder verworfen ist (auch wenn die Ansicht gerade nicht sichtbar ist).
    @ObservationIgnored public var beiEnde: (@MainActor () -> Void)?
    @ObservationIgnored private var puffer: [UInt32: Data] = [:]
    @ObservationIgnored private var naechsteSeq: UInt32 = 0
    @ObservationIgnored private var startSample: UInt64 = 0
    @ObservationIgnored private var socket: URLSessionWebSocketTask?
    @ObservationIgnored private var verbindung = 0
    @ObservationIgnored private var wiederverbinden = false
    @ObservationIgnored private var letzteNachricht = Date()
    @ObservationIgnored private var stoppZeit: Date?
    @ObservationIgnored private var stromZuEnde = false
    @ObservationIgnored private var aufnehmer: Aufnehmer?
    @ObservationIgnored private var verarbeitung: Task<Void, Never>?
    @ObservationIgnored private var waechter: Task<Void, Never>?

    public init(api: ApiClient, angelegt: AngelegteBehandlung, kontext: EintragModell.Kontext) {
        self.api = api
        id = angelegt.behandlung.id
        behandlerId = angelegt.behandlung.behandlerId
        token = angelegt.aufnahmeToken
        self.kontext = kontext
    }

    // MARK: Mikrofon

    /// Fragt beim ersten Mal nach dem Mikrofon. Vor dem Anlegen der Behandlung aufrufen.
    public static func mikrofonErlaubt() async -> Bool {
        #if os(iOS)
        return await AVAudioApplication.requestRecordPermission()
        #else
        switch AVCaptureDevice.authorizationStatus(for: .audio) {
        case .authorized: return true
        case .notDetermined: return await AVCaptureDevice.requestAccess(for: .audio)
        default: return false
        }
        #endif
    }

    public static var mikrofonHinweis: String {
        #if os(iOS)
        "Chairside darf das Mikrofon nicht verwenden. Bitte unter Einstellungen › Chairside › Mikrofon erlauben."
        #else
        "Chairside darf das Mikrofon nicht verwenden. Bitte unter Systemeinstellungen › Datenschutz & Sicherheit › Mikrofon erlauben."
        #endif
    }

    // MARK: Steuerung

    public func starten() {
        guard phase == .bereit else { return }
        let (strom, fortsetzung) = AsyncStream.makeStream(of: Aufnehmer.Ereignis.self)
        let a = Aufnehmer(ausgabe: fortsetzung)
        do {
            try a.starten()
        } catch {
            fehler = "Mikrofon lässt sich nicht starten: \(error.localizedDescription)"
            return
        }
        aufnehmer = a
        phase = .laeuft
        verarbeitung = Task { [weak self] in
            for await e in strom {
                self?.verarbeite(e)
            }
            self?.stromBeendet()
        }
        verbinden()
        waechterStarten()
    }

    public func pausieren() {
        guard phase == .laeuft else { return }
        aufnehmer?.pausieren()
        phase = .pausiert
    }

    public func fortsetzen() {
        guard phase == .pausiert else { return }
        do {
            try aufnehmer?.fortsetzen()
            phase = .laeuft
        } catch {
            fehler = "Mikrofon lässt sich nicht starten: \(error.localizedDescription)"
        }
    }

    /// Beendet die Aufnahme. Der Rest geht noch an den Server; `phase` wird `.fertig`, sobald er bestätigt.
    public func beenden() {
        guard phase == .laeuft || phase == .pausiert else { return }
        phase = .beendet
        stoppZeit = Date()
        aufnehmer?.beenden()
        aufnehmer = nil
    }

    /// Wenn der WebSocket nicht mehr will: über REST beenden. Fehlende Sekunden zählen dann als Stille.
    public func ueberServerBeenden() async {
        aktionLaeuft = true
        defer { aktionLaeuft = false }
        do {
            _ = try await api.stopp(id)
            fertig()
        } catch let f as ApiFehler where f.code == "zustand_ungueltig" {
            fertig()
        } catch {
            fehler = error.localizedDescription
        }
    }

    /// Sender vertauscht: Sender 1 steckt bei der Patient:in, Sender 2 bei der Ärzt:in.
    public private(set) var senderVertauscht = false

    /// Kanäle am Server umschalten (auch für schon Erkanntes). Geht bis kurz nach dem Stopp.
    public func senderVertauschen() async {
        aktionLaeuft = true
        defer { aktionLaeuft = false }
        let neu = !senderVertauscht
        do {
            try await api.kanaeleSetzen(id, links: neu ? "patient" : "arzt", rechts: neu ? "arzt" : "patient")
            senderVertauscht = neu
        } catch {
            fehler = error.localizedDescription
        }
    }

    /// Aufnahme verwerfen (nur die behandelnde Ärztin / der Arzt). Der Server löscht das Audio.
    public func verwerfen() async {
        guard phase == .laeuft || phase == .pausiert else { return }
        aktionLaeuft = true
        defer { aktionLaeuft = false }
        pausieren()
        do {
            try await api.abbrechen(id, grund: "Aufnahme verworfen")
            aufnehmer?.beenden()
            aufnehmer = nil
            schliessen()
            phase = .verworfen
            ende()
        } catch {
            fehler = error.localizedDescription
        }
    }

    // MARK: Blöcke

    private func verarbeite(_ e: Aufnehmer.Ereignis) {
        switch e {
        case let .stueck(s):
            let seq = naechsteSeq
            naechsteSeq += 1
            let block = LiveBlock.baue(seq: seq, startSample: startSample, pcm: s.pcm)
            startSample += UInt64(s.pcm.count / LiveBlock.bytesProSample)
            sekunden = Double(startSample) / Double(LiveBlock.rate)
            pegelLinks = s.links
            pegelRechts = s.rechts
            uebersteuert = s.uebersteuert
            mono = s.mono && max(s.links, s.rechts) > -55
            puffer[seq] = block
            offeneBloecke = puffer.count
            if verbunden { senden(block) }
        case let .eingang(name):
            eingang = name
        case let .fehler(text):
            fehler = text
        }
    }

    private func stromBeendet() {
        stromZuEnde = true
        if verbunden { stoppSenden() }
    }

    // MARK: Verbindung

    private func verbinden() {
        verbindung += 1
        let nr = verbindung
        let s = api.aufnahmeSocket(behandlung: id, token: token)
        socket = s
        letzteNachricht = Date()
        s.resume()
        Task { [weak self] in
            while true {
                do {
                    let m = try await s.receive()
                    guard let self, self.verbindung == nr else { return }
                    self.letzteNachricht = Date()
                    if case let .string(text) = m, let n = LiveNachricht.lies(text) {
                        self.verarbeite(n)
                    }
                } catch {
                    guard let self, self.verbindung == nr else { return }
                    self.getrennt()
                    return
                }
            }
        }
    }

    private func getrennt() {
        verbunden = false
        socket?.cancel(with: .goingAway, reason: nil)
        socket = nil
        guard phase != .fertig, phase != .verworfen, !wiederverbinden else { return }
        wiederverbinden = true
        Task { [weak self] in
            try? await Task.sleep(for: .seconds(2))
            guard let self else { return }
            self.wiederverbinden = false
            if self.phase != .fertig, self.phase != .verworfen { self.verbinden() }
        }
    }

    private func verarbeite(_ n: LiveNachricht) {
        switch n {
        case let .hallo(naechste, fehlt):
            verbunden = true
            let luecken = Set(fehlt)
            for seq in puffer.keys where Int(seq) < naechste && !luecken.contains(Int(seq)) {
                puffer[seq] = nil
            }
            for seq in puffer.keys.sorted() {
                if let b = puffer[seq] { senden(b) }
            }
            offeneBloecke = puffer.count
            if stromZuEnde { stoppSenden() }
        case let .ack(bis):
            for seq in puffer.keys where Int(seq) <= bis {
                puffer[seq] = nil
            }
            offeneBloecke = puffer.count
        case let .fehlt(liste):
            let verloren = liste.filter { puffer[UInt32($0)] == nil }
            for seq in liste {
                if let b = puffer[UInt32(seq)] { senden(b) }
            }
            if verloren.isEmpty {
                stoppSenden()
            } else {
                fehler = "\(verloren.count) s der Aufnahme fehlen am Server und sind hier nicht mehr vorhanden."
                stoppHaengt = true
            }
        case let .fehler(code, seq):
            if code == "aufnahme_beendet" {
                fertig()
            } else if let seq, let b = puffer[UInt32(seq)] {
                senden(b)
            } else if code != "befehl_unbekannt" {
                fehler = "Server: \(code)"
            }
        case .gestoppt:
            fertig()
        case .pegel, .pong, .unbekannt:
            break
        }
    }

    private func senden(_ block: Data) {
        socket?.send(.data(block)) { _ in }
    }

    private func stoppSenden() {
        guard phase == .beendet else { return }
        socket?.send(.string(#"{"typ":"stopp"}"#)) { _ in }
    }

    private func waechterStarten() {
        waechter = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(5))
                guard let self else { return }
                if self.verbunden {
                    // Toten WebSocket erkennen (WLAN weg, ohne dass die Verbindung sauber zugeht)
                    if Date().timeIntervalSince(self.letzteNachricht) > 20 {
                        self.getrennt()
                    } else {
                        self.socket?.send(.string(#"{"typ":"ping"}"#)) { _ in }
                    }
                }
                if let t = self.stoppZeit, self.phase == .beendet, Date().timeIntervalSince(t) > 20 {
                    self.stoppHaengt = true
                }
            }
        }
    }

    private func fertig() {
        aufnehmer?.beenden()
        aufnehmer = nil
        schliessen()
        phase = .fertig
        ende()
    }

    private func ende() {
        let b = beiEnde
        beiEnde = nil
        b?()
    }

    private func schliessen() {
        waechter?.cancel()
        verbindung += 1
        socket?.cancel(with: .normalClosure, reason: nil)
        socket = nil
        verbunden = false
        puffer = [:]
        offeneBloecke = 0
        stoppHaengt = false
    }
}

// MARK: - Mikrofon (läuft auf dem Audio-Thread)

/// Holt Audio vom Mikrofon und schneidet es in 1-s-Stücke (16 kHz, Stereo, Int16 interleaved).
/// Mono-Eingänge (eingebautes Mikrofon) werden auf beide Kanäle gelegt; der Server meldet das als „mono“.
final class Aufnehmer: @unchecked Sendable {
    struct Stueck: Sendable {
        let pcm: Data
        let links: Double
        let rechts: Double
        let uebersteuert: Bool
        let mono: Bool
    }

    enum Ereignis: Sendable {
        case stueck(Stueck)
        case eingang(String)
        case fehler(String)
    }

    enum Fehler: LocalizedError {
        case keinEingang
        var errorDescription: String? { "Kein Mikrofon gefunden." }
    }

    private let engine = AVAudioEngine()
    private let ausgabe: AsyncStream<Ereignis>.Continuation
    private let sperre = NSLock()
    private var sammel: [Int16] = []
    private var konverter: AVAudioConverter?
    private var ziel: AVAudioFormat?
    private var beobachter: NSObjectProtocol?
    private var laeuft = false

    private static let blockWerte = LiveBlock.rate * LiveBlock.kanaele

    init(ausgabe: AsyncStream<Ereignis>.Continuation) {
        self.ausgabe = ausgabe
    }

    func starten() throws {
        #if os(iOS)
        let s = AVAudioSession.sharedInstance()
        // .measurement: ohne Sprachverarbeitung (keine automatische Lautstärke, kein Filter)
        try s.setCategory(.record, mode: .measurement, options: [])
        try? s.setPreferredSampleRate(48_000)
        try s.setActive(true)
        Mikrofone.anwenden(s)
        if s.maximumInputNumberOfChannels >= 2 { try? s.setPreferredInputNumberOfChannels(2) }
        #else
        Mikrofone.anwenden(engine)
        #endif
        try motorStarten()
        beobachter = NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: engine,
                                                            queue: nil) { [weak self] _ in
            // Empfänger ab- oder angesteckt: mit dem neuen Eingang weitermachen
            self?.neuStarten()
        }
    }

    func pausieren() {
        motorAnhalten()
        abschliessen()
    }

    func fortsetzen() throws {
        try motorStarten()
    }

    func beenden() {
        if let beobachter { NotificationCenter.default.removeObserver(beobachter) }
        beobachter = nil
        motorAnhalten()
        abschliessen()
        ausgabe.finish()
        #if os(iOS)
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
        #endif
    }

    private func motorStarten() throws {
        let knoten = engine.inputNode
        let format = knoten.outputFormat(forBus: 0)
        guard format.sampleRate > 0, format.channelCount > 0 else { throw Fehler.keinEingang }
        let kanaele = min(format.channelCount, 2)
        guard let ziel = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: Double(LiveBlock.rate),
                                       channels: kanaele, interleaved: false),
              let k = AVAudioConverter(from: format, to: ziel)
        else { throw Fehler.keinEingang }
        if format.channelCount > 2 { k.channelMap = [0, 1] }
        sperre.lock()
        konverter = k
        self.ziel = ziel
        sperre.unlock()
        knoten.installTap(onBus: 0, bufferSize: 4096, format: format) { [weak self] puffer, _ in
            self?.umwandeln(puffer)
        }
        engine.prepare()
        try engine.start()
        laeuft = true
        ausgabe.yield(.eingang(Self.eingangName(kanaele: Int(format.channelCount))))
    }

    private func motorAnhalten() {
        guard laeuft else { return }
        engine.stop()
        engine.inputNode.removeTap(onBus: 0)
        laeuft = false
    }

    private func neuStarten() {
        guard laeuft else { return }
        motorAnhalten()
        do {
            try motorStarten()
        } catch {
            ausgabe.yield(.fehler("Mikrofon getrennt. Bitte Empfänger prüfen."))
        }
    }

    private static func eingangName(kanaele: Int) -> String {
        #if os(iOS)
        let name = AVAudioSession.sharedInstance().currentRoute.inputs.first?.portName ?? "Mikrofon"
        #else
        let name = Mikrofone.gewaehltName ?? AVCaptureDevice.default(for: .audio)?.localizedName ?? "Mikrofon"
        #endif
        return kanaele >= 2 ? "\(name) (Stereo)" : "\(name) (Mono)"
    }

    private func umwandeln(_ puffer: AVAudioPCMBuffer) {
        sperre.lock()
        defer { sperre.unlock() }
        guard let konverter, let ziel else { return }
        let kapazitaet = AVAudioFrameCount(Double(puffer.frameLength) * ziel.sampleRate / puffer.format.sampleRate) + 64
        guard let aus = AVAudioPCMBuffer(pcmFormat: ziel, frameCapacity: kapazitaet) else { return }
        var geliefert = false
        var fehler: NSError?
        konverter.convert(to: aus, error: &fehler) { _, status in
            if geliefert {
                status.pointee = .noDataNow
                return nil
            }
            geliefert = true
            status.pointee = .haveData
            return puffer
        }
        guard fehler == nil, let kanal = aus.floatChannelData else { return }
        let n = Int(aus.frameLength)
        let l = kanal[0]
        let r = aus.format.channelCount > 1 ? kanal[1] : kanal[0]
        sammel.reserveCapacity(sammel.count + 2 * n)
        for i in 0 ..< n {
            sammel.append(Self.int16(l[i]))
            sammel.append(Self.int16(r[i]))
        }
        while sammel.count >= Self.blockWerte {
            ausgeben(Array(sammel.prefix(Self.blockWerte)))
            sammel.removeFirst(Self.blockWerte)
        }
    }

    /// Rest als kürzeren Block ausgeben (bei Pause und Stopp).
    private func abschliessen() {
        sperre.lock()
        defer { sperre.unlock() }
        if !sammel.isEmpty {
            ausgeben(sammel)
            sammel = []
        }
    }

    private static func int16(_ x: Float) -> Int16 {
        Int16(max(-1, min(1, x)) * 32767)
    }

    /// Pegel wie am Server (live.pegel): RMS in dBFS je Kanal, Übersteuerung, beide Kanäle gleich.
    private func ausgeben(_ werte: [Int16]) {
        var summeL = 0.0, summeR = 0.0
        var spitze: Int16 = 0
        var gleich = true
        var i = 0
        while i + 1 < werte.count {
            let a = werte[i], b = werte[i + 1]
            summeL += Double(a) * Double(a)
            summeR += Double(b) * Double(b)
            spitze = max(spitze, a == .min ? .max : abs(a), b == .min ? .max : abs(b))
            if gleich, abs(Int(a) - Int(b)) > 3 { gleich = false }
            i += 2
        }
        let paare = Double(max(werte.count / 2, 1))
        func db(_ summe: Double) -> Double {
            let rms = (summe / paare).squareRoot() / 32768
            return rms > 0 ? max(-120, 20 * log10(rms)) : -120
        }
        let pcm = werte.withUnsafeBufferPointer { Data(buffer: $0) }
        ausgabe.yield(.stueck(Stueck(pcm: pcm, links: db(summeL), rechts: db(summeR),
                                     uebersteuert: spitze >= 32_700, mono: gleich)))
    }
}
