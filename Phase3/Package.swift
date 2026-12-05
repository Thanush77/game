// swift-tools-version: 5.10
import PackageDescription

let package = Package(name: "HaloPhase3", platforms: [.macOS(.v13), .iOS(.v17)],
    products: [.library(name: "HaloExperiments", targets: ["HaloExperiments"]),
               .executable(name: "halo-bench", targets: ["HaloBench"])],
    targets: [.target(name: "HaloExperiments"),
              .executableTarget(name: "HaloBench", dependencies: ["HaloExperiments"]),
              .testTarget(name: "HaloExperimentsTests", dependencies: ["HaloExperiments"])])
