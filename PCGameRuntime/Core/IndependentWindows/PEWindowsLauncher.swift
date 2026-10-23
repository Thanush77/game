import Foundation

// These IDs mirror enum PCIWFunction in PCIndependentWindows.h. They describe
// this backend's reviewed Win64 API surface, not arbitrary Windows exports.
public enum WindowsAPIFunction: UInt32, CaseIterable, Codable, Sendable {
    case getTickCount64 = 1
    case queryPerformanceCounter = 2
    case queryPerformanceFrequency = 3
    case getModuleHandleW = 4
    case getStdHandle = 5
    case writeFile = 6
    case exitProcess = 7
    case sleep = 8
    case registerClassExW = 9
    case createWindowExW = 10
    case showWindow = 11
    case updateWindow = 12
    case getClientRect = 13
    case peekMessageW = 14
    case translateMessage = 15
    case dispatchMessageW = 16
    case defWindowProcW = 17
    case postQuitMessage = 18
    case getDC = 19
    case releaseDC = 20
    case setDIBitsToDevice = 21
    case getLastError = 22
    case setLastError = 23
    case createThread = 24
    case getCurrentThreadId = 25
    case exitThread = 26
    case resumeThread = 27
    case suspendThread = 28
    case waitForSingleObject = 29
    case getExitCodeThread = 30
    case closeHandle = 31
    case createEventW = 32
    case setEvent = 33
    case resetEvent = 34
    case tlsAlloc = 35
    case tlsFree = 36
    case tlsGetValue = 37
    case tlsSetValue = 38

    public var library: String {
        switch self {
        case .registerClassExW, .createWindowExW, .showWindow, .updateWindow,
             .getClientRect, .peekMessageW, .translateMessage, .dispatchMessageW,
             .defWindowProcW, .postQuitMessage, .getDC, .releaseDC:
            return "user32.dll"
        case .setDIBitsToDevice:
            return "gdi32.dll"
        default:
            return "kernel32.dll"
        }
    }

    public var symbol: String {
        switch self {
        case .getTickCount64: return "GetTickCount64"
        case .queryPerformanceCounter: return "QueryPerformanceCounter"
        case .queryPerformanceFrequency: return "QueryPerformanceFrequency"
        case .getModuleHandleW: return "GetModuleHandleW"
        case .getStdHandle: return "GetStdHandle"
        case .writeFile: return "WriteFile"
        case .exitProcess: return "ExitProcess"
        case .sleep: return "Sleep"
        case .registerClassExW: return "RegisterClassExW"
        case .createWindowExW: return "CreateWindowExW"
        case .showWindow: return "ShowWindow"
        case .updateWindow: return "UpdateWindow"
        case .getClientRect: return "GetClientRect"
        case .peekMessageW: return "PeekMessageW"
        case .translateMessage: return "TranslateMessage"
        case .dispatchMessageW: return "DispatchMessageW"
        case .defWindowProcW: return "DefWindowProcW"
        case .postQuitMessage: return "PostQuitMessage"
        case .getDC: return "GetDC"
        case .releaseDC: return "ReleaseDC"
        case .setDIBitsToDevice: return "SetDIBitsToDevice"
        case .getLastError: return "GetLastError"
        case .setLastError: return "SetLastError"
        case .createThread: return "CreateThread"
        case .getCurrentThreadId: return "GetCurrentThreadId"
        case .exitThread: return "ExitThread"
        case .resumeThread: return "ResumeThread"
        case .suspendThread: return "SuspendThread"
        case .waitForSingleObject: return "WaitForSingleObject"
        case .getExitCodeThread: return "GetExitCodeThread"
        case .closeHandle: return "CloseHandle"
        case .createEventW: return "CreateEventW"
        case .setEvent: return "SetEvent"
        case .resetEvent: return "ResetEvent"
        case .tlsAlloc: return "TlsAlloc"
        case .tlsFree: return "TlsFree"
        case .tlsGetValue: return "TlsGetValue"
        case .tlsSetValue: return "TlsSetValue"
        }
    }
}

public struct WindowsImportBinding: Codable, Sendable, Equatable {
    public let library: String
    public let symbol: String
    public let iatRVA: UInt32
    public let function: WindowsAPIFunction
}

public struct WindowsUnsupportedImport: Codable, Sendable, Equatable {
    // Original spelling is retained so an unsupported executable can be
    // diagnosed without loading dependencies or substituting success stubs.
    public let library: String
    public let symbol: String
    public let ordinal: UInt16?
    public let iatRVA: UInt32
    public let delayed: Bool
}

public enum WindowsExecutableFeature: String, Codable, Sendable {
    case architecture, dll, subsystem, missingEntryPoint, tls, delayImports
}

public struct WindowsExecutablePreflight: Codable, Sendable {
    public let report: PEReport
    public let bindings: [WindowsImportBinding]
    public let unsupportedImports: [WindowsUnsupportedImport]
    public let unsupportedFeatures: [WindowsExecutableFeature]
    // Static imports cannot establish support for dynamically requested APIs,
    // exceptions, runtime-generated instructions, or a particular game.
}

public struct PreparedWindowsExecutable: Sendable {
    public let image: PEInterpreterImage
    public let bindings: [WindowsImportBinding]
}

public enum WindowsExecutablePreparationError: Error, LocalizedError, Sendable, Equatable {
    case unsupportedImports([WindowsUnsupportedImport])
    case unsupportedFeatures([WindowsExecutableFeature])

    public var errorDescription: String? {
        switch self {
        case let .unsupportedImports(imports):
            return "Unsupported Windows imports: " + imports.map {
                "\($0.library)!\($0.symbol) at IAT RVA 0x\(String($0.iatRVA, radix: 16))"
            }.joined(separator: ", ")
        case let .unsupportedFeatures(features):
            return "Unsupported Windows executable features: " + features.map(\.rawValue).joined(separator: ", ")
        }
    }
}

// Prepares a single executable as interpreter DATA and resolves its imports
// directly to the independent backend's typed gates. No DLL is loaded and no
// guest callback or instruction executes here. This is a bounded API catalog,
// not a Windows implementation sufficient for GTA or Direct3D.
public enum PEWindowsLauncher {
    public static func preflight(data: Data) throws -> WindowsExecutablePreflight {
        guard data.count <= 512 * 1024 * 1024 else { throw failure("FILE_LIMIT") }
        let report = try PEInspector.inspect(data: data)
        // PEInspector has already checked these header bounds. Read bytewise
        // and inspect both directory fields, including empty directories.
        let pe = Int(read(data, at: 0x3c, count: 4))
        let optional = pe + 24
        let is64 = report.format == "PE32+"
        let directoryStart = is64 ? 112 : 96
        let directoryCount = Int(read(data, at: optional + directoryStart - 4, count: 4))
        func directoryPresent(_ index: Int) -> Bool {
            guard index < directoryCount else { return false }
            let offset = optional + directoryStart + index * 8
            return read(data, at: offset, count: 4) != 0 || read(data, at: offset + 4, count: 4) != 0
        }
        var features: [WindowsExecutableFeature] = []
        if report.architecture != "x86-64" || !is64 { features.append(.architecture) }
        if read(data, at: pe + 22, count: 2) & 0x2000 != 0 { features.append(.dll) }
        if report.subsystem != 2 && report.subsystem != 3 { features.append(.subsystem) }
        if report.entryPointRVA == 0 { features.append(.missingEntryPoint) }
        // Static TLS is initialized independently for every guest thread.
        // Malformed directory/template/callback metadata fails in the image
        // loader; merely declaring TLS is no longer an unsupported feature.
        if directoryPresent(13) { features.append(.delayImports) }

        var bindings: [WindowsImportBinding] = []
        var unsupported: [WindowsUnsupportedImport] = []
        for item in report.imports {
            // Windows DLL names are case-insensitive; exported symbol names
            // are exact. Paths, extension aliases and ordinal guesses are not
            // part of this catalog.
            let function = item.ordinal == nil ? WindowsAPIFunction.allCases.first {
                $0.library == item.library.lowercased() && $0.symbol == item.symbol
            } : nil
            if let function {
                bindings.append(WindowsImportBinding(library: item.library, symbol: item.symbol,
                    iatRVA: item.iatRVA, function: function))
            } else {
                unsupported.append(WindowsUnsupportedImport(library: item.library, symbol: item.symbol,
                    ordinal: item.ordinal, iatRVA: item.iatRVA, delayed: item.delayed))
            }
        }
        return WindowsExecutablePreflight(report: report, bindings: bindings,
            unsupportedImports: unsupported, unsupportedFeatures: features)
    }

    public static func prepare(data: Data, loadBase: UInt64? = nil,
                               maxBytes: Int = 256 * 1024 * 1024) throws -> PreparedWindowsExecutable {
        guard maxBytes > 0, maxBytes <= 256 * 1024 * 1024 else { throw failure("IMAGE_LIMIT") }
        let preflight = try Self.preflight(data: data)
        guard preflight.unsupportedImports.isEmpty else {
            throw WindowsExecutablePreparationError.unsupportedImports(preflight.unsupportedImports)
        }
        guard preflight.unsupportedFeatures.isEmpty else {
            throw WindowsExecutablePreparationError.unsupportedFeatures(preflight.unsupportedFeatures)
        }
        let report = preflight.report
        let base = loadBase ?? report.imageBase
        guard report.imageSize >= 4096, report.imageSize & 4095 == 0,
              report.headersSize <= 4096, preflight.bindings.count <= 1024 else {
            throw failure("IMAGE_LAYOUT")
        }
        // Mirror the independent C backend's lower canonical guest range.
        // Its stack, gates and scratch area live below the 4 GiB minimum.
        guard base >= 0x100000000, base & 0xffff == 0,
              base <= 0x800000000000 - UInt64(report.imageSize) else {
            throw failure("BASE_ADDRESS")
        }
        var regions: [(start: UInt64, end: UInt64)] = []
        for section in report.sections {
            let start = UInt64(section.virtualAddress)
            let size = UInt64(max(section.virtualSize, section.rawSize))
            let rounded = (size + 4095) & ~UInt64(4095)
            guard size > 0, start >= 4096, start & 4095 == 0,
                  section.characteristics & 0xe0000000 != 0,
                  start <= UInt64(report.imageSize), rounded <= UInt64(report.imageSize) - start,
                  !regions.contains(where: { start < $0.end && $0.start < start + rounded }) else {
                throw failure("SECTION_LAYOUT")
            }
            regions.append((start, start + rounded))
        }
        let image = try PEInterpreterImageLoader.prepare(data: data, loadBase: loadBase, maxBytes: maxBytes)
        // Defense in depth: loader metadata must agree with preflight.
        guard !image.isDLL else { throw failure("IMAGE_METADATA") }
        var cells = Set<UInt32>()
        for binding in preflight.bindings {
            let rva = UInt64(binding.iatRVA)
            guard !cells.contains(where: { rva < UInt64($0)+8 && UInt64($0) < rva+8 }),
                  cells.insert(binding.iatRVA).inserted,
                  rva <= UInt64(image.bytes.count), UInt64(image.bytes.count) - rva >= 8,
                  image.report.sections.contains(where: { section in
                      let start = UInt64(section.virtualAddress)
                      let size = UInt64(max(section.virtualSize, section.rawSize))
                      return section.characteristics & 0x40000000 != 0 && rva >= start &&
                          rva - start <= size && size - (rva - start) >= 8
                  }) else { throw failure("IMPORT_CELL") }
        }
        // IAT bytes remain unbound here. The C backend writes typed gate
        // addresses into its guest copy BEFORE applying original section
        // protections, so a read-only IAT does not gain guest write access.
        return PreparedWindowsExecutable(image: image, bindings: preflight.bindings)
    }

    private static func read(_ data: Data, at offset: Int, count: Int) -> UInt64 {
        (0..<count).reduce(0) { $0 | UInt64(data[offset + $1]) << ($1 * 8) }
    }

    private static func failure(_ code: String) -> RuntimeFailure {
        RuntimeFailure("INDEPENDENT_WINDOWS", code, "prepare", "The executable could not be prepared safely.")
    }
}
