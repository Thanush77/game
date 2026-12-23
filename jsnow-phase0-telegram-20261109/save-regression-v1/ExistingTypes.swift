import Foundation
protocol HaloCloudTelegramRequesting {
    func send(_ request:[String:Any]) async throws -> [String:Any]
}
