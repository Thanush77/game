import Foundation

/// Developer-controlled adapter for StikDebug's documented debugserver API.
/// Uses the same allocation/full-page initialization as our working Mac path.
/// Phone-only execution still requires physical validation with the helper.
enum OnDeviceJITScript {
    static func make(contextJSON: String) -> String {
        "const cfg = \(contextJSON);\n" + source
    }
    static let source = #"""
    (function () {
        let attached = false, rx = 0n, readyAttempted = false;
        const pool = BigInt(cfg.pool), expected = BigInt(cfg.expectedBase);
        const deadline = Date.now() + 600000;
        function checkedCommand(packet) {
            const reply = send_command(packet);
            if (typeof reply !== "string" || !reply || /^E[0-9a-f]/i.test(reply))
                throw Error("Debugger rejected " + packet.substring(0, 24));
            return reply;
        }
        function command(packet) {
            if (Date.now() > deadline) throw Error("Preparation timed out");
            return checkedCommand(packet);
        }
        function hex(value) { return BigInt(value).toString(16); }
        function little(value, bytes) {
            let n = BigInt(value), result = "";
            for (let i = 0; i < bytes; i++) {
                result += Number(n & 255n).toString(16).padStart(2, "0"); n >>= 8n;
            }
            return result;
        }
        function read(address, bytes) {
            const result = command("m" + hex(address) + "," + bytes.toString(16));
            if (!new RegExp("^[0-9a-f]{" + bytes * 2 + "}$", "i").test(result))
                throw Error("Invalid debugger memory reply");
            return result.toLowerCase();
        }
        function write(address, bytes, data, cleanup = false) {
            const send = cleanup ? checkedCommand : command;
            if (send("M" + hex(address) + "," + bytes.toString(16) + ":" + data) !== "OK")
                throw Error("Short or failed debugger write");
        }
        function validate() {
            if (read(cfg.session, 8) !== little(cfg.nonce, 8)) throw Error("Stale launch session");
            if (read(cfg.placement, 4) !== little(1, 4)) throw Error("Game files are not ready");
            if (read(cfg.requested, 8) !== little(pool, 8)) throw Error("Pool size changed");
            if (read(cfg.ready, 4) !== little(0, 4)) throw Error("Pool already prepared");
        }
        try {
            if (get_pid() !== cfg.pid) throw Error("Wrong target process");
            if (pool !== 536870912n || expected < 0x119000000n) throw Error("Unsupported pool contract");
            const stop = command("vAttach;" + cfg.pid.toString(16));
            attached = true;
            if (!/^[TS][0-9a-f]{2}/i.test(stop)) throw Error("Target did not stop");
            const supported = command("qSupported");
            const packetMatch = /(?:^|;)PacketSize=([0-9a-f]+)/i.exec(supported);
            if (!packetMatch) throw Error("Debugger packet size unavailable");
            const packetLimit = parseInt(packetMatch[1], 16);
            let chunk = 16384;
            while (chunk * 2 + 64 > packetLimit) chunk /= 2;
            if (chunk < 256) throw Error("Debugger packets too small");
            validate();
            write(cfg.releaseRequest, 4, little(1, 4));
            let released = false;
            for (let attempt = 0; attempt < 8; attempt++) {
                const response = command("c");
                // Apple debugserver reports native Darwin SIGSTOP = 17.
                // SIGCONT (19) is not our reservation-handover stop.
                if (!/^[TS]11/i.test(response)) throw Error("Unexpected target signal");
                if (read(cfg.releaseCompleted, 4) === little(1, 4)) { released = true; break; }
            }
            if (!released || parseInt(read(cfg.releaseResult, 4).match(/../g).reverse().join(""), 16) >= 0x80000000)
                throw Error("Reservation handover failed");
            validate();
            const allocation = command("_M" + pool.toString(16) + ",rx");
            if (!/^[0-9a-f]+$/i.test(allocation)) throw Error("No executable allocation");
            rx = BigInt("0x" + allocation);
            const end = rx + pool;
            if (rx !== expected || rx % 16384n || end > (1n << 64n) ||
                (rx < 0x8000000000n && end > 0x7000000000n) ||
                (rx < 0x148000000n && end > 0x140000000n)) throw Error("Invalid executable range");
            // Initialize every byte, preserving the validated Mac method.
            // Do not replace this with sparse priming without device tests.
            const zeros = "00".repeat(chunk);
            for (let offset = 0n; offset < pool; offset += BigInt(chunk)) {
                write(rx + offset, chunk, zeros);
                if (offset % 67108864n === 0n) log("Preparing " + Number(offset >> 20n) + " / 512 MiB");
            }
            validate();
            write(cfg.address, 8, little(rx, 8));
            write(cfg.bytes, 8, little(pool, 8));
            readyAttempted = true;
            write(cfg.ready, 4, little(1, 4));
            if (command("D") !== "OK") throw Error("Debugger detach failed");
            attached = false;
            log("Executable pool handed over; return to PC Games.");
        } catch (error) {
            log("Preparation failed: " + String(error));
            if (attached) {
                try { write(cfg.failed, 4, little(1, 4), true); } catch (_) {}
                try { write(cfg.releaseRequest, 4, little(0, 4), true); } catch (_) {}
                let revoked = !readyAttempted;
                if (readyAttempted) {
                    try { write(cfg.ready, 4, little(0, 4), true); revoked = true; } catch (_) {}
                }
                if (revoked && rx) {
                    try { checkedCommand("_m" + rx.toString(16)); } catch (_) {}
                }
                // Never free a pool whose publication could not be revoked.
            }
            throw error;
        } finally {
            if (attached) {
                try { send_command("D"); } catch (_) {}
            }
        }
    })();
    """#
}
