import XCTest
@testable import RuntimeCore

final class PEInterpreterImageTests: XCTestCase {
    private var fixture: Data {
        get throws {
            let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            return try Data(contentsOf: root.appendingPathComponent("Fixtures/jit-free-tls-x64.exe"))
        }
    }
    private func put(_ value: UInt64, _ offset: Int, _ size: Int, _ data: inout Data) {
        for i in 0..<size { data[offset+i] = UInt8(truncatingIfNeeded: value >> (8*i)) }
    }
    private func word(_ data: Data, _ offset: Int) -> UInt64 {
        data.withUnsafeBytes { UInt64(littleEndian: $0.loadUnaligned(fromByteOffset: offset, as: UInt64.self)) }
    }
    func testStaticTLSMetadataAndImmutableFile() throws {
        let data = try fixture
        let image = try PEInterpreterImageLoader.prepare(data: data)
        XCTAssertEqual(image.bytes.count, 0x6000)
        XCTAssertEqual(image.loadBase, 0x140000000)
        XCTAssertEqual(image.tls, PEStaticTLS(templateRVA: 0x4100, templateBytes: 16,
            zeroFillBytes: 16, indexRVA: 0x2040, alignment: 16, callbackRVAs: [0x1100]))
        XCTAssertEqual(image.relocationEntries, 5)
        XCTAssertEqual(image.relocatedFields, 0)
        XCTAssertEqual(word(image.bytes,0x4100),7)
        XCTAssertEqual(word(data,0xc00),0x140004100)
    }
    func testPositiveAndNegativeBaseRelocationsPreserveTLSAndCallbackRVAs() throws {
        let source = try fixture
        for base: UInt64 in [0x150000000, 0x130000000] {
            let image = try PEInterpreterImageLoader.prepare(data: source, loadBase: base)
            XCTAssertEqual(image.loadBase,base)
            XCTAssertEqual(image.relocatedFields,5)
            XCTAssertEqual(word(image.bytes,0x4000),base+0x4100)
            XCTAssertEqual(word(image.bytes,0x4040),base+0x1100)
            XCTAssertEqual(word(image.bytes,0x98+24),base)
            XCTAssertEqual(image.tls?.callbackRVAs,[0x1100])
            XCTAssertEqual(image.tls?.indexRVA,0x2040)
        }
        XCTAssertEqual(word(source,0xc00),0x140004100)
    }
    func testLoaderBudgetsAndAddressAlignment() throws {
        let data = try fixture
        XCTAssertThrowsError(try PEInterpreterImageLoader.prepare(data:data,maxBytes:4096))
        XCTAssertThrowsError(try PEInterpreterImageLoader.prepare(data:data,maxTLSBytes:31))
        XCTAssertThrowsError(try PEInterpreterImageLoader.prepare(data:data,loadBase:0x140000001))
        var oversized=data; put(0x20000,0x98+56,4,&oversized)
        XCTAssertThrowsError(try PEInterpreterImageLoader.prepare(data:oversized,loadBase:0xffffffffffff0000))
        var flags=data; put(0x23,0x96,2,&flags)
        XCTAssertThrowsError(try PEInterpreterImageLoader.prepare(data:flags,loadBase:0x150000000))
    }
    func testMalformedTLSFieldsAreRejected() throws {
        let original=try fixture
        for (value,offset,size) in [(UInt64.max,0xc00,8),(0,0xc10,8),(0x140001000,0xc10,8),
                                   (0x140002000,0xc40,8),(UInt64.max,0xc18,8),
                                   (UInt64(UInt32.max),0xc20,4),(0xf00000,0xc24,4)] {
            var data=original;put(value,offset,size,&data)
            XCTAssertThrowsError(try PEInterpreterImageLoader.prepare(data:data),"offset \(offset)")
        }
    }
    func testTLSCallbacksMayBeEmptyAndTemplateMayBeZeroLength() throws {
        var data=try fixture;put(0,0xc40,8,&data)
        XCTAssertEqual(try PEInterpreterImageLoader.prepare(data:data).tls?.callbackRVAs,[])
        put(0,0xc00,8,&data);put(0,0xc08,8,&data);put(0,0xc10,8,&data);put(0,0xc20,4,&data)
        let image=try PEInterpreterImageLoader.prepare(data:data)
        XCTAssertEqual(image.tls?.totalBytes,0);XCTAssertNil(image.tls?.indexRVA)
    }
    func testBadRelocationBlocksAndKindsAreRejected() throws {
        let original=try fixture
        for (value,offset,size) in [(UInt64(6),0xe04,4),(24,0xe04,4),
                                   (0x4001,0xe00,4),(0x3000,0xe08,2),(0xaFFF,0xe08,2)] {
            var data=original;put(value,offset,size,&data)
            // The last mutation points within the image; make its page the final page.
            if value==0xaFFF { put(0x5000,0xe00,4,&data) }
            XCTAssertThrowsError(try PEInterpreterImageLoader.prepare(data:data,loadBase:0x150000000))
        }
    }
    func testTLSCallbackArrayRequiresBoundedTerminator() throws {
        var data=try fixture
        for offset in stride(from:0xc40,to:0xe00,by:8) { put(0x140001100,offset,8,&data) }
        XCTAssertThrowsError(try PEInterpreterImageLoader.prepare(data:data))
    }
    func testDirectoryMutationCorpusDoesNotTrapOrAllocateUnboundedMemory() throws {
        let original=try fixture
        for offset in stride(from:0xc00,to:0xc28,by:4) {
            var data=original;put(UInt64(UInt32.max),offset,4,&data)
            _ = try? PEInterpreterImageLoader.prepare(data:data,maxTLSBytes:4096)
        }
    }
    func testAMD64HeaderDoesNotAdmitARM64ECHybridCode() throws {
        var data=try fixture
        put(0x4120,0x98+112+10*8,4,&data)
        put(208,0x98+116+10*8,4,&data)
        put(208,0xd20,4,&data)
        put(0,0xd20+200,8,&data)
        XCTAssertNoThrow(try PEInterpreterImageLoader.prepare(data:data))
        put(0x140004180,0xd20+200,8,&data)
        XCTAssertThrowsError(try PEInterpreterImageLoader.prepare(data:data)) { error in
            XCTAssertEqual((error as? RuntimeFailure)?.code,"HYBRID_CODE_NOT_SUPPORTED")
        }
        put(0,0xd20+200,8,&data)
        put(200,0x98+116+10*8,4,&data)
        XCTAssertThrowsError(try PEInterpreterImageLoader.prepare(data:data))
    }
}
