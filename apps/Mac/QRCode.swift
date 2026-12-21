import AppKit
import CoreImage.CIFilterBuiltins
import SwiftUI

/// QR-Code aus Text (Kopplungs-JSON), scharf vergrößert. Leer, wenn CoreImage nichts liefert.
struct QRCodeBild: View {
    let text: String
    var groesse: CGFloat = 220

    var body: some View {
        if let bild = Self.erzeuge(text) {
            Image(nsImage: bild)
                .interpolation(.none)
                .resizable()
                .frame(width: groesse, height: groesse)
                .accessibilityLabel("QR-Code zum Koppeln")
        } else {
            Text("QR-Code nicht verfügbar").foregroundStyle(.secondary)
        }
    }

    static func erzeuge(_ text: String) -> NSImage? {
        let filter = CIFilter.qrCodeGenerator()
        filter.message = Data(text.utf8)
        filter.correctionLevel = "M"
        guard let roh = filter.outputImage else { return nil }
        let bild = roh.transformed(by: CGAffineTransform(scaleX: 10, y: 10))
        let rep = NSCIImageRep(ciImage: bild)
        let ns = NSImage(size: rep.size)
        ns.addRepresentation(rep)
        return ns
    }
}

/// Text in die Zwischenablage.
@MainActor
func inZwischenablage(_ text: String) {
    NSPasteboard.general.clearContents()
    NSPasteboard.general.setString(text, forType: .string)
}
