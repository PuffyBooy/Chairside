#if os(iOS)
import AVFoundation
import SwiftUI
import UIKit

/// QR-Code mit der Kamera lesen (Koppeln am iPad). Liefert den Text des ersten Codes und schließt.
public struct QRScannerBlatt: View {
    let gelesen: (String) -> Void
    @Environment(\.dismiss) private var schliessen
    @State private var fehler: String?

    public init(gelesen: @escaping (String) -> Void) {
        self.gelesen = gelesen
    }

    public var body: some View {
        NavigationStack {
            ZStack {
                Color.black.ignoresSafeArea()
                if let fehler {
                    ContentUnavailableView("Kamera nicht verfügbar", systemImage: "camera.slash", description: Text(fehler))
                        .foregroundStyle(.white)
                } else {
                    QRKamera(gelesen: { text in
                        gelesen(text)
                        schliessen()
                    }, fehler: { fehler = $0 })
                    .ignoresSafeArea()
                    RoundedRectangle(cornerRadius: 24)
                        .strokeBorder(.white.opacity(0.85), lineWidth: 3)
                        .frame(width: 320, height: 320)
                }
            }
            .navigationTitle("QR-Code vom Mac scannen")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Abbrechen") { schliessen() } }
            }
        }
    }
}

private struct QRKamera: UIViewControllerRepresentable {
    let gelesen: (String) -> Void
    let fehler: (String) -> Void

    func makeUIViewController(context: Context) -> KameraController {
        let c = KameraController()
        c.gelesen = gelesen
        c.fehler = fehler
        return c
    }

    func updateUIViewController(_ uiViewController: KameraController, context: Context) {}
}

final class KameraController: UIViewController, AVCaptureMetadataOutputObjectsDelegate {
    var gelesen: ((String) -> Void)?
    var fehler: ((String) -> Void)?
    private let sitzung = AVCaptureSession()
    private var vorschau: AVCaptureVideoPreviewLayer?
    private var fertig = false

    override func viewDidLoad() {
        super.viewDidLoad()
        Task { @MainActor in
            guard await AVCaptureDevice.requestAccess(for: .video) else {
                fehler?("Chairside darf die Kamera nicht verwenden. Bitte unter Einstellungen › Chairside › Kamera erlauben.")
                return
            }
            einrichten()
        }
    }

    private func einrichten() {
        guard let kamera = AVCaptureDevice.default(for: .video), let eingang = try? AVCaptureDeviceInput(device: kamera),
              sitzung.canAddInput(eingang)
        else {
            fehler?("Keine Kamera gefunden (im Simulator gibt es keine). Kopplungstext stattdessen einfügen.")
            return
        }
        sitzung.addInput(eingang)
        let ausgabe = AVCaptureMetadataOutput()
        guard sitzung.canAddOutput(ausgabe) else { return }
        sitzung.addOutput(ausgabe)
        ausgabe.setMetadataObjectsDelegate(self, queue: .main)
        ausgabe.metadataObjectTypes = [.qr]
        let ebene = AVCaptureVideoPreviewLayer(session: sitzung)
        ebene.videoGravity = .resizeAspectFill
        ebene.frame = view.bounds
        view.layer.addSublayer(ebene)
        vorschau = ebene
        let s = sitzung
        DispatchQueue.global(qos: .userInitiated).async { s.startRunning() }
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        vorschau?.frame = view.bounds
        if let verbindung = vorschau?.connection, verbindung.isVideoRotationAngleSupported(0) {
            verbindung.videoRotationAngle = Self.winkel(view.window?.windowScene?.interfaceOrientation)
        }
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        let s = sitzung
        DispatchQueue.global(qos: .userInitiated).async { s.stopRunning() }
    }

    func metadataOutput(_ output: AVCaptureMetadataOutput, didOutput objekte: [AVMetadataObject], from connection: AVCaptureConnection) {
        guard !fertig, let code = objekte.compactMap({ $0 as? AVMetadataMachineReadableCodeObject }).first,
              let text = code.stringValue
        else { return }
        fertig = true
        gelesen?(text)
    }

    private static func winkel(_ o: UIInterfaceOrientation?) -> CGFloat {
        switch o {
        case .landscapeLeft: return 180
        case .landscapeRight: return 0
        case .portraitUpsideDown: return 270
        default: return 90
        }
    }
}
#endif
