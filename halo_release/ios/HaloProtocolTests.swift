//  HaloProtocolTests.swift
//  Proves the Swift wire format is byte-identical to the Python reference.
//
//  Add protocol_vectors.json to the test target's Copy Bundle Resources phase.
//  If any of these fail, the phone and the host disagree about the wire format
//  and the stream will silently produce garbage — fix this before testing on a
//  device.

import XCTest
@testable import HaloClient

final class HaloProtocolTests: XCTestCase {

    struct Vectors: Decodable {
        struct Video: Decodable {
            let frame_id: UInt32, payload_len: Int, capture_ns: UInt64
            let is_key: Bool, frag_count: Int
            let first_packet_hex: String, last_packet_len: Int
        }
        struct Input: Decodable { let fields: [Int64], hex: String }
        struct Control: Decodable { let subtype: UInt8, hex: String }
        struct Constants: Decodable {
            let magic: UInt8, video_header_size: Int
            let input_packet_size: Int, mtu_payload: Int
        }
        let video: [Video], input: [Input], control: [Control], constants: Constants
    }

    private func loadVectors() throws -> Vectors {
        let url = try XCTUnwrap(
            Bundle(for: Self.self).url(forResource: "protocol_vectors", withExtension: "json"),
            "protocol_vectors.json is not in the test bundle")
        return try JSONDecoder().decode(Vectors.self, from: Data(contentsOf: url))
    }

    private func hex(_ s: String) -> Data {
        var d = Data(); var i = s.startIndex
        while i < s.endIndex {
            let j = s.index(i, offsetBy: 2)
            d.append(UInt8(s[i..<j], radix: 16)!); i = j
        }
        return d
    }

    func testConstantsMatch() throws {
        let c = try loadVectors().constants
        XCTAssertEqual(c.magic, Halo.magic)
        XCTAssertEqual(c.video_header_size, Halo.videoHeaderSize)
        XCTAssertEqual(c.mtu_payload, Halo.mtuPayload)
        XCTAssertEqual(c.input_packet_size, 28)
    }

    func testVideoHeaderParsing() throws {
        for v in try loadVectors().video {
            let h = try XCTUnwrap(VideoHeader(hex(v.first_packet_hex)),
                                  "failed to parse header for frame \(v.frame_id)")
            XCTAssertEqual(h.frameID, v.frame_id)
            XCTAssertEqual(h.captureNs, v.capture_ns)
            XCTAssertEqual(h.isKey, v.is_key)
            XCTAssertEqual(Int(h.fragCount), v.frag_count)
            XCTAssertEqual(h.fragIdx, 0)
        }
    }

    func testInputEncodingIsByteIdentical() throws {
        for v in try loadVectors().input {
            var st = InputState()
            st.buttons = UInt32(truncatingIfNeeded: v.fields[2])
            st.lx = Int16(truncatingIfNeeded: v.fields[3])
            st.ly = Int16(truncatingIfNeeded: v.fields[4])
            st.rx = Int16(truncatingIfNeeded: v.fields[5])
            st.ry = Int16(truncatingIfNeeded: v.fields[6])
            let got = st.encode(seq: UInt32(truncatingIfNeeded: v.fields[0]),
                                clientNs: UInt64(bitPattern: v.fields[1]))
            XCTAssertEqual(got, hex(v.hex), "input packet differs from the Python reference")
        }
    }

    func testControlEncoding() throws {
        for c in try loadVectors().control {
            XCTAssertEqual(haloControl(c.subtype), hex(c.hex))
        }
    }

    /// Fragments arriving shuffled must still rebuild the exact original bytes.
    func testReassemblyIsOrderIndependent() {
        let payload = Data((0..<(Halo.mtuPayload * 5 + 7)).map { UInt8($0 % 251) })
        var packets: [Data] = []
        let count = (payload.count + Halo.mtuPayload - 1) / Halo.mtuPayload
        for i in 0..<count {
            let lo = i * Halo.mtuPayload
            let hi = min(lo + Halo.mtuPayload, payload.count)
            var p = Data([Halo.magic, Halo.tVideo, i == count - 1 ? Halo.fLast : 0, 0])
            withUnsafeBytes(of: UInt32(3).bigEndian)      { p.append(contentsOf: $0) }
            withUnsafeBytes(of: UInt16(i).bigEndian)      { p.append(contentsOf: $0) }
            withUnsafeBytes(of: UInt16(count).bigEndian)  { p.append(contentsOf: $0) }
            withUnsafeBytes(of: UInt64(42).bigEndian)     { p.append(contentsOf: $0) }
            p.append(payload[lo..<hi])
            packets.append(p)
        }
        packets.shuffle()
        let r = HaloReassembler()
        var done: HaloReassembler.Completed?
        for p in packets { if let c = r.add(p) { done = c } }
        let c = XCTUnwrap_(done)
        XCTAssertEqual(c.data, payload, "shuffled reassembly corrupted the frame")
        XCTAssertEqual(c.captureNs, 42)
    }

    private func XCTUnwrap_(_ v: HaloReassembler.Completed?) -> HaloReassembler.Completed {
        guard let v else { XCTFail("frame never completed"); fatalError() }
        return v
    }

    /// Annex-B splitting must handle both 3- and 4-byte start codes.
    func testAnnexBSplit() {
        let d = Data([0,0,0,1, 0x67, 1, 2,  0,0,1, 0x68, 3,  0,0,0,1, 0x65, 9, 9])
        let nals = HaloVideoDecoder.splitAnnexB(d)
        XCTAssertEqual(nals.count, 3)
        XCTAssertEqual(nals[0], Data([0x67, 1, 2]))
        XCTAssertEqual(nals[1], Data([0x68, 3]))
        XCTAssertEqual(nals[2], Data([0x65, 9, 9]))
    }
}
