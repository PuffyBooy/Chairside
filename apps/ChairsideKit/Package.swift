// swift-tools-version: 5.10
// Gemeinsamer Code für die Mac- und die iPad-App.
//   ChairsideKern: Modelle, API-Client, Schlüssel, Theming-Logik (ohne SwiftUI, mit Tests)
//   ChairsideUI:   Design-Bausteine nach DESIGN.md und der gemeinsame App-Zustand (Kopplung, Anmeldung)
import PackageDescription

let package = Package(
    name: "ChairsideKit",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [
        .library(name: "ChairsideKern", targets: ["ChairsideKern"]),
        .library(name: "ChairsideUI", targets: ["ChairsideUI"]),
    ],
    targets: [
        .target(name: "ChairsideKern"),
        .target(name: "ChairsideUI", dependencies: ["ChairsideKern"]),
        .testTarget(name: "ChairsideKernTests", dependencies: ["ChairsideKern"]),
    ]
)
