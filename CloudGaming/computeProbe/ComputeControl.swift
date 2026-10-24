// SPDX-License-Identifier: GPL-3.0-or-later
// Worker-side bounded ordered input. No networking, game download or phone code.
import Foundation
import Darwin

struct ComputeControlSnapshot {
    var sequence: UInt64=0
    var sentAt=0.0
    var x=0
    var paused=false
    var finished=false
    var finishReason="deadline"
    var accepted=0, rejected=0, pauses=0, resumes=0
}

final class ComputeControl {
    private let lock=NSLock()
    private var state=ComputeControlSnapshot()
    private var window=0.0, count=0
    func snapshot() -> ComputeControlSnapshot {
        lock.lock();defer{lock.unlock()};return state
    }
    private func finish(_ reason:String) {
        lock.lock();defer{lock.unlock()}
        if !state.finished { state.finished=true;state.finishReason=reason;state.x=0 }
    }
    private func readExactly(_ bytes:Int) throws -> Data? {
        var result=Data(count:bytes),offset=0
        while offset<bytes {
            let received=result.withUnsafeMutableBytes { Darwin.read(STDIN_FILENO,$0.baseAddress!.advanced(by:offset),bytes-offset) }
            if received<0 && errno==EINTR { continue }
            if received<0 || (received==0 && offset>0) { throw HallowStreamFailure.invalidMessage }
            if received==0 { return nil }
            offset+=received
        }
        return result
    }
    private func accept(_ message:HallowStreamMessage) throws {
        try message.validate()
        lock.lock();defer{lock.unlock()}
        if message.kind == .bye {
            state.finished=true;state.finishReason="client-exit";state.x=0;return
        }
        guard [.input,.pause,.resume].contains(message.kind) else { throw HallowStreamFailure.invalidMessage }
        let now=ProcessInfo.processInfo.systemUptime
        if now-window>=1 { window=now;count=0 };count+=1
        guard message.sequence>state.sequence, count<=120 else { state.rejected+=1;return }
        if message.kind == .pause && !state.paused { state.pauses+=1 }
        if message.kind == .resume && state.paused { state.resumes+=1 }
        if message.kind == .pause { state.paused=true }
        if message.kind == .resume { state.paused=false }
        state.sequence=message.sequence;state.sentAt=message.sentAt
        state.x=message.kind == .input && !state.paused ? message.x : 0
        state.accepted+=1
    }
    func start() {
        DispatchQueue.global(qos:.userInitiated).async { [self] in
            do {
                while true {
                    guard let prefix=try readExactly(4) else { finish("input-eof");return }
                    let length=prefix.reduce(0){($0<<8)|Int($1)}
                    guard (1...4096).contains(length), let bytes=try readExactly(length) else { throw HallowStreamFailure.invalidLength }
                    try accept(JSONDecoder().decode(HallowStreamMessage.self,from:bytes))
                    if snapshot().finished { return }
                }
            } catch { finish("invalid-input") }
        }
    }
}
