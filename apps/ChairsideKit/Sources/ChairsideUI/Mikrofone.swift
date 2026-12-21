import AVFoundation
import Foundation
import SwiftUI
#if os(macOS)
import AudioToolbox
import CoreAudio
#endif

/// Mikrofon für die Aufnahme wählen (z. B. den DJI-Empfänger statt des eingebauten Mikrofons).
/// Die Wahl gilt pro Gerät und wird bei jeder Aufnahme angewendet. Fehlt das gewählte Mikrofon,
/// nimmt die App das Standard-Eingabegerät des Systems.
public enum Mikrofone {
    public struct Mikrofon: Identifiable, Hashable, Sendable {
        public let id: String
        public let name: String
    }

    private static let schluessel = "chairside.mikrofon"

    /// Gewähltes Mikrofon (ID), `nil` = Standard des Systems.
    public static var gewaehlt: String? {
        get { UserDefaults.standard.string(forKey: schluessel) }
        set { UserDefaults.standard.set(newValue, forKey: schluessel) }
    }

    /// Angeschlossene Mikrofone.
    public static func verfuegbar() -> [Mikrofon] {
        #if os(iOS)
        let s = AVAudioSession.sharedInstance()
        // Ohne Aufnahme-Kategorie liefert iOS die externen Eingänge nicht
        try? s.setCategory(.record, mode: .measurement, options: [])
        return (s.availableInputs ?? []).map { Mikrofon(id: $0.uid, name: $0.portName) }
        #else
        let suche = AVCaptureDevice.DiscoverySession(deviceTypes: [.microphone, .external], mediaType: .audio,
                                                     position: .unspecified)
        return suche.devices.map { Mikrofon(id: $0.uniqueID, name: $0.localizedName) }
        #endif
    }

    /// Name des gewählten Mikrofons, sofern angeschlossen.
    public static var gewaehltName: String? {
        guard let id = gewaehlt else { return nil }
        return verfuegbar().first { $0.id == id }?.name
    }

    #if os(iOS)
    /// Vor dem Start der Aufnahme (Sitzung aktiv): bevorzugten Eingang setzen.
    static func anwenden(_ s: AVAudioSession) {
        guard let id = gewaehlt, let port = s.availableInputs?.first(where: { $0.uid == id }) else { return }
        try? s.setPreferredInput(port)
    }
    #else
    /// Vor dem Start der Engine: Eingabegerät der Engine setzen (die Systemeinstellung bleibt unverändert).
    static func anwenden(_ engine: AVAudioEngine) {
        guard let id = gewaehlt, let geraet = geraeteID(uid: id), let einheit = engine.inputNode.audioUnit else { return }
        var wert = geraet
        AudioUnitSetProperty(einheit, kAudioOutputUnitProperty_CurrentDevice, kAudioUnitScope_Global, 0, &wert,
                             UInt32(MemoryLayout<AudioDeviceID>.size))
    }

    /// AVCaptureDevice.uniqueID ist bei Audiogeräten die CoreAudio-UID.
    private static func geraeteID(uid: String) -> AudioDeviceID? {
        var adresse = AudioObjectPropertyAddress(mSelector: kAudioHardwarePropertyTranslateUIDToDevice,
                                                 mScope: kAudioObjectPropertyScopeGlobal,
                                                 mElement: kAudioObjectPropertyElementMain)
        var cfUID: CFString = uid as CFString
        var id = AudioDeviceID(kAudioObjectUnknown)
        var groesse = UInt32(MemoryLayout<AudioDeviceID>.size)
        let status = withUnsafePointer(to: &cfUID) { zeiger in
            AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &adresse,
                                       UInt32(MemoryLayout<CFString>.size), zeiger, &groesse, &id)
        }
        return status == noErr && id != kAudioObjectUnknown ? id : nil
    }
    #endif
}

/// Auswahl des Mikrofons (Einstellungen am iPad und am Raum-Mac).
public struct MikrofonWahl: View {
    @State private var liste: [Mikrofone.Mikrofon] = []
    @State private var auswahl = ""

    public init() {}

    public var body: some View {
        Picker("Mikrofon", selection: $auswahl) {
            Text("Standard des Systems").tag("")
            ForEach(liste) { m in Text(m.name).tag(m.id) }
            // Gewählt, aber gerade nicht angeschlossen
            if !auswahl.isEmpty, !liste.contains(where: { $0.id == auswahl }) {
                Text("Gewähltes Mikrofon (nicht angeschlossen)").tag(auswahl)
            }
        }
        .onAppear(perform: laden)
        .onChange(of: auswahl) { _, neu in Mikrofone.gewaehlt = neu.isEmpty ? nil : neu }
    }

    private func laden() {
        liste = Mikrofone.verfuegbar()
        auswahl = Mikrofone.gewaehlt ?? ""
    }
}
