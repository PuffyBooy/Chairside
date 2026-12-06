import AVFoundation
import Foundation
import Observation
import SwiftUI

/// Spielt einen Abschnitt des Gesprächs ab (5 s davor, 2 s danach). Nur Ärzt:innen, steht im Audit.
@MainActor
@Observable
public final class Nachhoeren {
    public private(set) var spielt: String?
    public private(set) var laedt: String?
    @ObservationIgnored private var spieler: AVAudioPlayer?
    public var fehler: String?

    public init() {}

    public func umschalten(_ abschnitt: String, laden: () async throws -> Data) async {
        if spielt == abschnitt {
            stopp()
            return
        }
        stopp()
        laedt = abschnitt
        defer { laedt = nil }
        do {
            let daten = try await laden()
            #if os(iOS)
            try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio)
            try? AVAudioSession.sharedInstance().setActive(true)
            #endif
            let s = try AVAudioPlayer(data: daten)
            s.play()
            spieler = s
            spielt = abschnitt
            let dauer = s.duration
            Task { [weak self] in
                try? await Task.sleep(for: .seconds(dauer + 0.2))
                if self?.spielt == abschnitt { self?.stopp() }
            }
        } catch {
            fehler = error.localizedDescription
        }
    }

    public func stopp() {
        spieler?.stop()
        spieler = nil
        spielt = nil
    }
}

/// Kleiner Abspielknopf neben einem Zitat.
public struct NachhoerKnopf: View {
    let abschnitt: String
    let nachhoeren: Nachhoeren
    let eintrag: EintragModell
    var groesse: Font = .body

    public init(abschnitt: String, nachhoeren: Nachhoeren, eintrag: EintragModell, groesse: Font = .body) {
        self.abschnitt = abschnitt
        self.nachhoeren = nachhoeren
        self.eintrag = eintrag
        self.groesse = groesse
    }

    public var body: some View {
        Button {
            Task { await nachhoeren.umschalten(abschnitt) { try await eintrag.audio(abschnitt: abschnitt) } }
        } label: {
            if nachhoeren.laedt == abschnitt {
                ProgressView().controlSize(.small)
            } else {
                Image(systemName: nachhoeren.spielt == abschnitt ? "stop.circle" : "play.circle").font(groesse)
            }
        }
        .buttonStyle(.plain)
        .help("Diese Stelle anhören")
        .accessibilityLabel(nachhoeren.spielt == abschnitt ? "Anhören beenden" : "Diese Stelle anhören")
    }
}
