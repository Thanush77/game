import Foundation
import Darwin

public struct HostMetrics: Codable, Sendable {
    public let physicalFootprintBytes: UInt64?
    public let thermalState: String
    public let thermalAction: String
    public let sampledAt: Date

    public static func sample() -> HostMetrics {
        var info = task_vm_info_data_t()
        var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<integer_t>.size)
        let result = withUnsafeMutablePointer(to: &info) { pointer in
            pointer.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
                task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count)
            }
        }
        let state: String
        let action: String
        switch ProcessInfo.processInfo.thermalState {
        case .nominal: state = "nominal"; action = "Configured workload"
        case .fair: state = "fair"; action = "Reduce workload when runtime is available"
        case .serious: state = "serious"; action = "Suspend conformance workloads"
        case .critical: state = "critical"; action = "Suspend conformance workloads"
        @unknown default: state = "unknown"; action = "No thermal assumption"
        }
        return .init(physicalFootprintBytes: result == KERN_SUCCESS ? info.phys_footprint : nil,
                     thermalState: state, thermalAction: action, sampledAt: Date())
    }
    public static var architecture: String {
        #if arch(arm64)
        return "ARM64"
        #elseif arch(x86_64)
        return "x86-64"
        #else
        return "unknown"
        #endif
    }
    public static var testEnvironment: String {
        #if targetEnvironment(simulator)
        return "SIMULATOR TEST"
        #elseif os(iOS)
        return "PHYSICAL IPHONE TEST"
        #else
        return "MAC TEST"
        #endif
    }
}
