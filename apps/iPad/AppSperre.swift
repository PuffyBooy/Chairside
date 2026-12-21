import ChairsideUI
import SwiftUI
import UIKit
import UIKit.UIGestureRecognizerSubclass

/// App-Sperre am iPad: nach einigen Minuten ohne Berührung zurück zum Anmeldebildschirm (PIN), außer während
/// einer Aufnahme. Nötig, weil der Tagesplan die Sitzung am Server offen hält.
enum AppSperre {
    static let nachSekunden: TimeInterval = 5 * 60
}

/// Merkt jede Berührung im Fenster, ohne sie abzufangen.
struct BedienungsMelder: UIViewRepresentable {
    let beiBedienung: () -> Void

    func makeUIView(context: Context) -> MelderView {
        let v = MelderView()
        v.beiBedienung = beiBedienung
        v.isUserInteractionEnabled = false
        return v
    }

    func updateUIView(_ uiView: MelderView, context: Context) {
        uiView.beiBedienung = beiBedienung
    }

    final class MelderView: UIView {
        var beiBedienung: (() -> Void)?
        private var erkenner: BeruehrungsErkenner?

        override func didMoveToWindow() {
            super.didMoveToWindow()
            if let erkenner { erkenner.view?.removeGestureRecognizer(erkenner) }
            guard let window else { return }
            let e = BeruehrungsErkenner { [weak self] in self?.beiBedienung?() }
            window.addGestureRecognizer(e)
            erkenner = e
        }
    }
}

/// Erkennt nichts, meldet nur „berührt“ und lässt alles durch.
private final class BeruehrungsErkenner: UIGestureRecognizer, UIGestureRecognizerDelegate {
    private let gemeldet: () -> Void

    init(gemeldet: @escaping () -> Void) {
        self.gemeldet = gemeldet
        super.init(target: nil, action: nil)
        cancelsTouchesInView = false
        delaysTouchesBegan = false
        delaysTouchesEnded = false
        delegate = self
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent) {
        gemeldet()
        state = .failed
    }

    func gestureRecognizer(_ g: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool {
        true
    }
}
