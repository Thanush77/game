// swift-tools-version: 5.9
import PackageDescription
let package=Package(name:"HaloWire",platforms:[.macOS(.v13)],products:[.library(name:"HaloWire",targets:["HaloWire"])],
    targets:[.target(name:"HaloWire",path:"ios",exclude:["AppDelegate.swift","HaloViewController.swift","HaloDisplay120.swift","HaloProtocolTests.swift","Info.plist"],sources:["HaloProtocol.swift","HaloReassembler.swift","HaloConnection.swift","HaloVideoDecoder.swift","HaloFrameMailbox.swift"]),
        .testTarget(name:"HaloWireTests",dependencies:["HaloWire"],path:"Tests",resources:[.copy("protocol_vectors.json")])],
    swiftLanguageVersions:[.v5])
