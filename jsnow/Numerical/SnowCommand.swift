// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

@main enum SnowCommand {
    static func main() throws {
        let args = CommandLine.arguments
        guard args.count == 3 && ["--checks","--bench","--bench-direct","--profile"].contains(args[1]) else {
            throw SnowError.invalid("usage: snow-command --checks|--bench|--bench-direct|--profile OUTPUT_DIRECTORY")
        }
        let output = URL(fileURLWithPath: args[2],isDirectory: true)
        try FileManager.default.createDirectory(at: output,withIntermediateDirectories: false)
        let report: [String: Any]
        switch args[1] {
        case "--checks": report = try SnowChecks.run(output: output)
        case "--profile": report = try SnowBench.profile()
        case "--bench-direct": report = try SnowBench.run(output: output,reuseShading: false)
        default: report = try SnowBench.run(output: output)
        }
        let data = try JSONSerialization.data(withJSONObject: report,options: [.prettyPrinted,.sortedKeys])
        try data.write(to: output.appendingPathComponent("receipt.json"))
        print(String(data: data,encoding: .utf8)!.prefix(500))
    }
}
