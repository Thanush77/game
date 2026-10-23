// swift-tools-version: 5.10
import PackageDescription

let package = Package(
    name: "PCGameRuntime",
    platforms: [.macOS(.v13), .iOS(.v17)],
    products: [.library(name: "RuntimeCore", targets: ["RuntimeCore"]),
               .executable(name: "runtime-tool", targets: ["RuntimeTool"])],
    targets: [
        .target(name: "RuntimeCore", path: "PCGameRuntime/Core",
                exclude: ["CPUTranslation/README.md", "Audio/README.md", "Networking/README.md", "GameLibrary/README.md"],
                linkerSettings: [.linkedFramework("CoreGraphics")]),
        .executableTarget(name: "RuntimeTool", dependencies: ["RuntimeCore"], path: "PCGameRuntime/CLI"),
        .testTarget(name: "RuntimeCoreTests", dependencies: ["RuntimeCore"], path: "PCGameRuntime/Tests")
    ]
)
