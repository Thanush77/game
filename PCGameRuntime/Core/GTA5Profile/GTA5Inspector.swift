import Foundation

public struct GameInspection: Codable, Sendable {
    public let executable: String
    public let pe: PEReport
    public let recognizedFiles: [String]
    public let missingFiles: [String]
    public let graphicsEvidence: [String]
    public let warnings: [String]
    public var structurallyValid: Bool { missingFiles.isEmpty && pe.architecture == "x86-64" && pe.format == "PE32+" }
}

public enum GTA5Inspector {
    public static func inspect(folder: URL) throws -> GameInspection {
        let items = try FileManager.default.contentsOfDirectory(at: folder, includingPropertiesForKeys: [.isSymbolicLinkKey])
        var names: [String: URL] = [:]
        for item in items {
            let key = item.lastPathComponent.lowercased()
            guard names[key] == nil else {
                throw RuntimeFailure("GTA5", "CASE_COLLISION", "inspect", "The folder contains ambiguous case-insensitive filenames.")
            }
            names[key] = item
        }
        guard let executable = names["gta5.exe"] ?? names["gta5_enhanced.exe"] else {
            throw RuntimeFailure("GTA5", "EXE_MISSING", "inspect", "Select the installation folder containing GTA5.exe or GTA5_Enhanced.exe.")
        }
        guard try executable.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink != true else {
            throw RuntimeFailure("GTA5", "SYMLINK", "inspect", "Executable must be a regular file inside the selected folder.")
        }
        let pe = try PEInspector.inspect(url: executable)
        let required = ["common.rpf", "update", "x64"]
        let missing = try required.filter { key in
            guard let file = names[key] else { return true }
            let values = try file.resourceValues(forKeys: [.isSymbolicLinkKey, .isDirectoryKey, .isRegularFileKey])
            return values.isSymbolicLink == true || (key == "common.rpf" ? values.isRegularFile != true : values.isDirectory != true)
        }
        let known = required + ["playgtav.exe", "gtavlauncher.exe", "steam_api64.dll", "eossdk-win64-shipping.dll", "settings.xml"]
        let graphics = pe.libraries.filter { ["d3d9", "d3d10", "d3d11", "d3d12", "dxgi", "vulkan"].contains(where: $0.lowercased().contains) }
        return GameInspection(executable: executable.lastPathComponent, pe: pe,
            recognizedFiles: known.filter { names[$0] != nil }, missingFiles: missing,
            graphicsEvidence: graphics,
            warnings: ["Structural detection is not an ownership, integrity, or launchability check.",
                       "Edition, full archive inventory, dynamically loaded graphics APIs and legitimate launcher requirements still require validation."])
    }
}

public struct GTA5Settings: Codable, Sendable {
    public var width = 1280
    public var height = 720
    public var targetFPS = 30
    public var msaa = 0
    public var quality = "low"
    public init() {}
}
