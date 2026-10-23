import Foundation
import RuntimeCore

@main
struct RuntimeTool {
    static func main() async {
        do {
            let args = Array(CommandLine.arguments.dropFirst())
            guard let command = args.first else { throw usage() }
            switch command {
            case "lab-benchmark":
                FileHandle.standardOutput.write(try await HallowLabBenchmarks.run()); print("")
            case "inspect":
                guard args.count == 2 else { throw usage() }
                try output(PEInspector.inspect(url: URL(fileURLWithPath: args[1])))
            case "map":
                guard args.count == 2 else { throw usage() }
                let url = URL(fileURLWithPath: args[1])
                let size = try url.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0
                guard size <= 64 * 1024 * 1024 else { throw RuntimeFailure("PE", "FILE_LIMIT", "load", "Conformance file too large.") }
                try output(PEImageLoader.load(data: Data(contentsOf: url)))
            case "prepare-interpreter":
                guard args.count == 2 || args.count == 3 else { throw usage() }
                let url = URL(fileURLWithPath: args[1])
                let size = try url.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0
                guard size <= 512 * 1024 * 1024 else { throw RuntimeFailure("PE", "FILE_LIMIT", "load", "Executable exceeds the preparation file limit.") }
                var base: UInt64?
                if args.count == 3 {
                    let value = args[2].lowercased()
                    guard let parsed = UInt64(value.hasPrefix("0x") ? String(value.dropFirst(2)) : value, radix: 16) else { throw usage() }
                    base = parsed
                }
                let image = try PEInterpreterImageLoader.prepare(data: Data(contentsOf: url, options: .mappedIfSafe), loadBase: base)
                try output(InterpreterPreparationMetadata(image))
            case "detect":
                guard args.count == 2 else { throw usage() }
                try output(GTA5Inspector.inspect(folder: URL(fileURLWithPath: args[1])))
            case "import-copy":
                guard args.count == 3 else { throw usage() }
                let result = try await GameImporter().importGame(from: URL(fileURLWithPath: args[1]),
                    into: ContainerStore(root: URL(fileURLWithPath: args[2])), mode: .copy)
                try output(result)
            case "metal-test":
                let cache = args.count > 1 ? URL(fileURLWithPath: args[1]) : nil
                let result = try MetalSmokeTest.run(cacheDirectory: cache)
                try output(result)
                if !result.passed { exit(2) }
            case "metrics": try output(HostMetrics.sample())
            default: throw usage()
            }
        } catch {
            // CLI stderr can contain local file paths; never include it in app diagnostics.
            FileHandle.standardError.write(Data("\(error.localizedDescription)\n".utf8))
            exit(1)
        }
    }
    static func output<T: Encodable>(_ value: T) throws { FileHandle.standardOutput.write(try JSONReport.data(value)); print("") }
    static func usage() -> RuntimeFailure {
        .init("CLI", "USAGE", "arguments", "runtime-tool inspect EXE | map EXE | prepare-interpreter EXE [BASE_HEX] | detect FOLDER | import-copy FOLDER CONTAINERS | metal-test [CACHE] | metrics | lab-benchmark")
    }
}

private struct InterpreterPreparationMetadata: Encodable {
    let scope = "Guest data and initialization metadata only; no execution"
    let architecture: String
    let imageBytes: Int
    let preferredBase: UInt64
    let loadBase: UInt64
    let entryRVA: UInt32
    let relocationEntries: Int
    let relocatedFields: Int
    let tls: PEStaticTLS?
    let importCount: Int
    let libraries: [String]
    let windowsImportsResolved = false
    let gameExecuted = false
    init(_ image: PEInterpreterImage) {
        architecture = image.report.architecture; imageBytes = image.bytes.count
        preferredBase = image.report.imageBase; loadBase = image.loadBase; entryRVA = image.report.entryPointRVA
        relocationEntries = image.relocationEntries; relocatedFields = image.relocatedFields
        tls = image.tls; importCount = image.report.imports.count; libraries = image.report.libraries
    }
}
