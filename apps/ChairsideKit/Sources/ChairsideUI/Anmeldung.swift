import ChairsideKern
import Observation
import SwiftUI

/// Logik des Anmeldebildschirms, gleich für Mac und iPad. Die Ansichten unterscheiden sich nur im Aussehen.
@MainActor
@Observable
public final class AnmeldeModell {
    /// Standardlänge der PIN am Server (`[server] pin_laenge`).
    public static let pinLaenge = 6

    public private(set) var kacheln: [Kachel] = []
    public var gewaehlt: Kachel? {
        didSet {
            if oldValue != gewaehlt {
                pin = ""
                fehler = nil
            }
        }
    }

    public private(set) var pin = ""
    public private(set) var laeuft = false
    public var fehler: String?

    public let zustand: AppZustand

    public init(zustand: AppZustand) { self.zustand = zustand }

    public var hatTouchID: Bool {
        guard let gewaehlt else { return false }
        return zustand.touchIDSchluessel(fuer: gewaehlt.kuerzel) != nil
    }

    public func laden() async {
        do {
            kacheln = try await zustand.kacheln()
            if let g = gewaehlt, !kacheln.contains(g) { gewaehlt = nil }
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
    }

    public func ziffer(_ z: String) {
        guard !laeuft, pin.count < Self.pinLaenge else { return }
        pin += z
        fehler = nil
        if pin.count == Self.pinLaenge { Task { await mitPIN() } }
    }

    public func setzePIN(_ text: String) {
        pin = String(text.filter(\.isNumber).prefix(Self.pinLaenge))
        fehler = nil
    }

    public func loeschen() {
        guard !laeuft, !pin.isEmpty else { return }
        pin.removeLast()
    }

    public func mitPIN() async {
        guard let k = gewaehlt, !pin.isEmpty, !laeuft else { return }
        laeuft = true
        defer { laeuft = false }
        let eingabe = pin
        do {
            try await zustand.anmeldenPIN(kuerzel: k.kuerzel, pin: eingabe)
            zustand.touchIDAnbieten(pin: eingabe)
            pin = ""
        } catch {
            pin = ""
            fehler = error.localizedDescription
        }
    }

    public func mitTouchID() async {
        guard let k = gewaehlt, !laeuft else { return }
        laeuft = true
        defer { laeuft = false }
        do {
            try await zustand.anmeldenTouchID(kuerzel: k.kuerzel)
        } catch SchluesselFehler.abgebrochen {
            // still: PIN bleibt möglich
        } catch {
            fehler = error.localizedDescription
        }
    }
}

/// Kopplung mit dem Zentralserver. Einmal pro Gerät; Code und Fingerabdruck zeigt der Server bei
/// `chairside server init` bzw. die Zentrale unter „Räume & Mikros“ (später als QR-Code).
public struct KopplungsAnsicht: View {
    @Environment(AppZustand.self) private var zustand
    @Environment(\.praxis) private var praxis

    @State private var server = ""
    @State private var code = ""
    @State private var fingerabdruck = ""
    @State private var laeuft = false
    @State private var fehler: String?
    @State private var scannen = false

    public init() {}

    public var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            HStack(spacing: 12) {
                PraxisLogo(groesse: 40)
                VStack(alignment: .leading, spacing: 2) {
                    Text("Gerät koppeln").font(.title2.weight(.semibold))
                    Text("Einmal pro Gerät. Die Angaben zeigt der Server bei der Einrichtung.")
                        .foregroundStyle(Farbe.textGedaempft)
                }
            }

            Form {
                TextField("Server-Adresse", text: $server, prompt: Text("https://praxis-server.local:8443"))
                    .autocorrectionDisabled()
                    #if os(iOS)
                    .textContentType(.URL)
                    .textInputAutocapitalization(.never)
                    .keyboardType(.URL)
                    #endif
                TextField("Kopplungscode", text: $code)
                    .autocorrectionDisabled()
                    #if os(iOS)
                    .textInputAutocapitalization(.characters)
                    #endif
                TextField("Fingerabdruck der Praxis-CA", text: $fingerabdruck, prompt: Text("64 Zeichen, z. B. 3f2a…"), axis: .vertical)
                    .font(.body.monospaced())
                    .autocorrectionDisabled()
                    #if os(iOS)
                    .textInputAutocapitalization(.never)
                    #endif
            }
            .formStyle(.grouped)
            .scrollDisabled(true)
            .frame(maxHeight: 260)

            #if os(iOS)
            Button {
                scannen = true
            } label: {
                Label("QR-Code scannen", systemImage: "qrcode.viewfinder")
                    .frame(maxWidth: .infinity, minHeight: 44)
            }
            .buttonStyle(.bordered)
            #endif

            Text("Den QR-Code zeigt die Mac-App unter „Räume & Geräte“ › „Gerät koppeln“. Den Kopplungstext von dort kann man auch komplett ins Feld „Server-Adresse“ einfügen.")
                .font(.footnote)
                .foregroundStyle(Farbe.textGedaempft)

            FehlerText(fehler)

            HStack {
                Spacer()
                Button {
                    Task { await koppeln() }
                } label: {
                    if laeuft { ProgressView().controlSize(.small) } else { Text("Koppeln") }
                }
                .buttonStyle(PrimaerKnopfStil())
                .disabled(laeuft || server.isEmpty || (code.isEmpty && KopplungsDaten.ausQR(server) == nil))
                .keyboardShortcut(.defaultAction)
            }
        }
        .padding(28)
        .frame(maxWidth: 560)
        #if os(iOS)
        .sheet(isPresented: $scannen) {
            QRScannerBlatt { text in
                if KopplungsDaten.ausQR(text) != nil {
                    server = text
                } else {
                    fehler = "Das ist kein Chairside-QR-Code."
                }
            }
        }
        #endif
        .onChange(of: server) { _, neu in
            if let qr = KopplungsDaten.ausQR(neu) {
                server = qr.server
                code = qr.code
                fingerabdruck = qr.caSha256 ?? ""
            }
        }
    }

    private func koppeln() async {
        laeuft = true
        defer { laeuft = false }
        do {
            try await zustand.koppeln(server: server, code: code, caSha256: fingerabdruck)
            fehler = nil
        } catch {
            fehler = error.localizedDescription
        }
    }
}
