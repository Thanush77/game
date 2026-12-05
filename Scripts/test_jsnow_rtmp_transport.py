#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent wire fixtures for the bounded transport, never remote compute proof."""
import asyncio
import importlib.util
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jsnow_rtmp_tested', ROOT / 'jsnow/Runtime/TelegramRTMPTransport.py')
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


async def reader(data, size=128):
    source = asyncio.StreamReader()
    # Fragmented delivery must not change wire framing.
    for pos in range(0, len(data), 3):
        source.feed_data(data[pos:pos + 3])
    source.feed_eof()
    result = m.ChunkReader(source)
    result.size = size
    return result


class WireTests(unittest.IsolatedAsyncioTestCase):
    def test_conventional_literal_video_control(self):
        name = 'literal_control_tested'
        spec = importlib.util.spec_from_file_location(name, ROOT / 'jsnow/Runtime/TelegramLiteralVideoControl.py')
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        control = module.LiteralVideoControl()
        first = control.frame([0, 1] * 10)
        self.assertEqual(first.nals[0][0] & 31, 5)
        self.assertLess(len(first.avcc_sample()), m.MAX_MESSAGE)
        for _ in range(44):
            copied = control.frame()
            self.assertEqual(copied.nals[0][0] & 31, 1)
            self.assertLess(len(copied.avcc_sample()), 32)
        next_idr = control.frame([1, 0] * 10)
        self.assertEqual(next_idr.nals[0][0] & 31, 5)
        self.assertNotEqual(first.nals, next_idr.nals)
        with self.assertRaises(ValueError):
            control.frame([0] * 20)

    def test_adts_demux_and_invalid_modes(self):
        # Independently constructed one-byte payload with frame_length8,
        # AAC-LC48k mono, one raw data block, no CRC. Demux only, not AAC validity.
        frame = bytes.fromhex('fff14c40011ffc') + b'x'
        self.assertEqual(m.adts_frames(frame + frame), (b'\x11\x88', (b'x', b'x')))
        self.assertEqual(m.adts_frames(bytes.fromhex('fff94c40011ffc') + b'x'), (b'\x11\x88', (b'x',)))
        for bad in (b'', frame[:-1], bytes.fromhex('fff15040011ffc') + b'x',
                    bytes.fromhex('fff14c80011ffc') + b'x', frame + b'garbage'):
            with self.subTest(data=bad.hex()), self.assertRaises(ValueError):
                m.adts_frames(bad)

    def test_amf_known_bytes_and_rejections(self):
        expected = bytes.fromhex('02000474657374003ff000000000000005030001780101000009')
        self.assertEqual(m.amf('test') + m.amf(1) + m.amf(None) + m.amf({'x': True}), expected)
        self.assertEqual(m.unamf(expected), ['test', 1, None, {'x': True}])
        self.assertEqual(m.unamf(bytes.fromhex('0800000001000178004000000000000000000009')), [{'x': 2}])
        self.assertEqual(m.amf_ecma({'x': 2}), bytes.fromhex('0800000001000178004000000000000000000009'))
        with self.assertRaises(ValueError):
            m.amf_ecma([])
        self.assertEqual(m.unamf(bytes.fromhex('0a0000000205000000000000000000')), [[None, 0]])
        for bad in (b'\x02\0\x02x', b'\x01\x02', b'\x11', b'\0' + struct.pack('>d', float('nan')),
                    bytes.fromhex('030001780500017805000009'), b'\x0a\0\0\0\x41'):
            with self.subTest(data=bad.hex()), self.assertRaises(ValueError):
                m.unamf(bad)
        for bad in ('x' * 65536, {'': 1}, float('inf')):
            with self.assertRaises(ValueError):
                m.amf(bad)

    async def test_stream_metadata_uses_ecma_not_command_object(self):
        publisher = m.TelegramRTMPPublisher()
        publisher.stream = 1
        sent = []

        async def capture(kind, data, **kwargs):
            sent.append((kind, data))

        publisher.send = capture
        await publisher.configure_video((bytes.fromhex('674d001f80'), b'\x68'),
                                        framerate=15, width=320, height=240)
        # This fixture tests metadata framing only, not these placeholder SPS/PPS.
        payload = sent[0][1]
        prefix = m.amf('@setDataFrame') + m.amf('onMetaData')
        self.assertEqual(sent[0][0], 18)
        self.assertEqual(payload[:len(prefix)], prefix)
        self.assertEqual(payload[len(prefix)], 8)
        properties = m.unamf(payload)[2]
        self.assertEqual((properties['width'], properties['height'], properties['framerate']), (320, 240, 15))
        self.assertTrue(properties['hasVideo'])
        self.assertFalse(properties['hasAudio'])

    async def test_fixed_format_zero_header(self):
        # Header independently spelled out: kind9, stream1, timestamp42, three bytes.
        raw = bytes.fromhex('0800002a0000030901000000616263')
        self.assertEqual(m.chunks(9, b'abc', 1, 42, 8), raw)
        r = await reader(raw)
        message = await r.next()
        self.assertEqual((message.kind, message.stream, message.timestamp, message.data), (9, 1, 42, b'abc'))

    async def test_continuations_and_interleaving(self):
        # Two chunks on csid8 with a complete csid2 control message in between.
        raw = bytes.fromhex('0800000000000309010000006162')
        raw += bytes.fromhex('0200000000000104000000007a') + b'\xc8c'
        r = await reader(raw, size=2)
        first, second = await r.next(), await r.next()
        self.assertEqual(first.data, b'z')
        self.assertEqual(second.data, b'abc')
        self.assertEqual(m.chunks(9, b'abc', 1, 0, 8, size=2), bytes.fromhex('0800000000000309010000006162c863'))

    async def test_relative_and_compressed_headers(self):
        raw = bytes.fromhex('0300000a000001140100000061')
        raw += bytes.fromhex('430000050000011462')  # fmt1 delta5
        raw += bytes.fromhex('8300000763')  # fmt2 delta7
        raw += bytes.fromhex('c364')  # fmt3 repeats delta7 for new message
        r = await reader(raw)
        messages = [await r.next() for _ in range(4)]
        self.assertEqual([v.timestamp for v in messages], [10, 15, 22, 29])
        self.assertEqual([v.data for v in messages], [b'a', b'b', b'c', b'd'])

    async def test_extended_timestamp_and_chunk_id(self):
        raw = bytes.fromhex('00') + bytes((6,))  # csid70
        raw += bytes.fromhex('ffffff0000030901000000010000006162')
        raw += bytes((0xc0, 6)) + bytes.fromhex('0100000063')
        r = await reader(raw, size=2)
        result = await r.next()
        self.assertEqual((result.timestamp, result.data), (16777216, b'abc'))

    async def test_invalid_transport_stops(self):
        invalid = [bytes.fromhex('430000000000011461'),  # no relative context
                   bytes.fromhex('030000000400011400000000'),  # too large
                   bytes.fromhex('0300000000000314000000006162') + bytes.fromhex('03000000000001140000000063')]
        for data in invalid:
            r = await reader(data, size=2)
            with self.subTest(data=data.hex()), self.assertRaises(ValueError):
                await r.next()
        r = await reader(bytes.fromhex('03000000000003140000000061'))
        with self.assertRaises(asyncio.IncompleteReadError):
            await r.next()
        for args in [(9, b'a', 0, 0, 1), (9, b'a', 0, 0xffffff, 3), (9, b'x' * (m.MAX_MESSAGE + 1))]:
            with self.assertRaises(ValueError):
                m.chunks(*args)

    async def test_endpoint_guard_before_connect(self):
        for url in ('https://example.org/s/', 'rtmps://attacker.example/s/',
                    'rtmp://user:password@dc1.rtmp.t.me/s/', 'rtmp://dc1.rtmp.t.me/s/?key=x'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                await m.TelegramRTMPPublisher().connect(url, 'synthetic')


if __name__ == '__main__':
    unittest.main()
