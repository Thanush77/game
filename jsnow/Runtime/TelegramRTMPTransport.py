# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded RTMP publishing transport. No decoder, renderer or state evaluator.

Original implementation of the Adobe RTMP 1.0 chunk/AMF0 wire format, limited
to the messages needed for one short synthetic stream. This is transport, not
evidence that the receiving service decodes or executes the supplied media.
"""

import asyncio
from dataclasses import dataclass
import math
from pathlib import Path
import secrets
import ssl
import struct
from urllib.parse import urlsplit

MAX_MESSAGE = 262144
MAX_RECEIVED = 2097152


def adts_frames(data):
    """Demux bounded AAC-LC mono48k transport fixtures; never decode audio."""
    if not 7 <= len(data) <= 65536:
        raise ValueError('ADTS input bound')
    pos, frames = 0, []
    while pos < len(data):
        header = data[pos:pos + 7]
        if len(header) != 7 or header[0] != 255 or header[1] & 0xf6 != 0xf0:
            raise ValueError('Unsupported ADTS framing')
        if not header[1] & 1 or header[2] >> 6 != 1 or (header[2] >> 2) & 15 != 3:
            raise ValueError('Expected AAC-LC48k without CRC')
        channels = ((header[2] & 1) << 2) | (header[3] >> 6)
        length = ((header[3] & 3) << 11) | (header[4] << 3) | (header[5] >> 5)
        if channels != 1 or header[6] & 3 or length <= 7 or pos + length > len(data):
            raise ValueError('Unsupported/truncated ADTS frame')
        frames.append(data[pos + 7:pos + length])
        if len(frames) > 128:
            raise ValueError('ADTS frame count bound')
        pos += length
    return b'\x11\x88', tuple(frames)


def amf(value):
    if value is None:
        return b'\x05'
    if type(value) is bool:
        return bytes((1, int(value)))
    if type(value) in (int, float) and math.isfinite(value):
        return b'\0' + struct.pack('>d', value)
    if type(value) is str:
        raw = value.encode('utf-8')
        if len(raw) > 65535:
            raise ValueError('AMF string bound')
        return b'\x02' + len(raw).to_bytes(2, 'big') + raw
    if type(value) is dict and len(value) <= 64:
        result = bytearray(b'\x03')
        for key, item in value.items():
            if type(key) is not str or not 1 <= len(key.encode()) <= 1024:
                raise ValueError('AMF property bound')
            raw = key.encode()
            result += len(raw).to_bytes(2, 'big') + raw + amf(item)
        return bytes(result) + b'\0\0\x09'
    raise ValueError('Unsupported AMF value')


def amf_ecma(value):
    """FLV onMetaData uses an ECMA array, not an AMF object marker."""
    if type(value) is not dict:
        raise ValueError('Metadata requires a bounded property map')
    body = amf(value)
    return b'\x08' + len(value).to_bytes(4, 'big') + body[1:]


def unamf(data):
    """Parse bounded command data; never print returned server descriptions."""
    if len(data) > MAX_MESSAGE:
        raise ValueError('AMF input bound')
    pos = 0

    def take(count):
        nonlocal pos
        if count < 0 or pos + count > len(data):
            raise ValueError('Truncated AMF')
        result = data[pos:pos + count]
        pos += count
        return result

    def value(depth=0):
        nonlocal pos
        if depth > 8:
            raise ValueError('AMF nesting bound')
        kind = take(1)[0]
        if kind == 0:
            result = struct.unpack('>d', take(8))[0]
            if not math.isfinite(result):
                raise ValueError('Nonfinite AMF')
            return result
        if kind == 1:
            raw = take(1)[0]
            if raw not in (0, 1):
                raise ValueError('Invalid AMF bool')
            return bool(raw)
        if kind in (2, 12):
            size = int.from_bytes(take(2 if kind == 2 else 4), 'big')
            if size > 65535:
                raise ValueError('AMF string bound')
            return take(size).decode('utf-8')
        if kind in (5, 6):
            return None
        if kind in (3, 8):
            if kind == 8:
                if int.from_bytes(take(4), 'big') > 64:
                    raise ValueError('AMF array bound')
            result = {}
            while True:
                if data[pos:pos + 3] == b'\0\0\x09':
                    take(3)
                    return result
                if len(result) >= 64:
                    raise ValueError('AMF object bound')
                size = int.from_bytes(take(2), 'big')
                if not 1 <= size <= 1024:
                    raise ValueError('AMF key bound')
                key = take(size).decode('utf-8')
                if key in result:
                    raise ValueError('Duplicate AMF key')
                result[key] = value(depth + 1)
        if kind == 10:
            count = int.from_bytes(take(4), 'big')
            if count > 64:
                raise ValueError('AMF array bound')
            return [value(depth + 1) for _ in range(count)]
        raise ValueError('Unsupported AMF type')

    result = []
    while pos < len(data):
        if len(result) >= 64:
            raise ValueError('AMF command bound')
        result.append(value())
    return result


def chunks(kind, payload, stream=0, timestamp=0, csid=3, size=128):
    if not (2 <= csid <= 63 and 1 <= size <= 65536 and
            0 <= timestamp < 0xffffff and 0 <= stream <= 0xffffffff and
            0 <= kind <= 255 and len(payload) <= MAX_MESSAGE):
        raise ValueError('RTMP outgoing bound')
    header = (bytes((csid,)) + timestamp.to_bytes(3, 'big') +
              len(payload).to_bytes(3, 'big') + bytes((kind,)) +
              stream.to_bytes(4, 'little'))
    result = bytearray(header)
    result += payload[:size]
    for pos in range(size, len(payload), size):
        result += bytes((0xc0 | csid,)) + payload[pos:pos + size]
    return bytes(result)


@dataclass
class Message:
    kind: int
    stream: int
    timestamp: int
    data: bytes


class ChunkReader:
    def __init__(self, reader):
        self.reader = reader
        self.size = 128
        self.states = {}
        self.bytes_read = 0

    async def take(self, count):
        if self.bytes_read + count > MAX_RECEIVED:
            raise ValueError('RTMP receive budget')
        data = await self.reader.readexactly(count)
        self.bytes_read += count
        return data

    async def next(self):
        while True:
            byte = (await self.take(1))[0]
            fmt, csid = byte >> 6, byte & 63
            if csid == 0:
                csid = 64 + (await self.take(1))[0]
            elif csid == 1:
                csid = 64 + int.from_bytes(await self.take(2), 'little')
            if csid not in self.states:
                if fmt != 0 or len(self.states) >= 32:
                    raise ValueError('Missing/bounded RTMP chunk context')
                self.states[csid] = None
            prev = self.states[csid]
            if fmt != 3:
                if prev and prev['body']:
                    raise ValueError('Overlapping RTMP message')
                count = (11, 7, 3)[fmt]
                raw = await self.take(count)
                stamp = int.from_bytes(raw[:3], 'big')
                extended = stamp == 0xffffff
                if extended:
                    stamp = int.from_bytes(await self.take(4), 'big')
                if fmt == 0:
                    state = {'time': stamp, 'delta': 0,
                             'length': int.from_bytes(raw[3:6], 'big'),
                             'kind': raw[6], 'stream': int.from_bytes(raw[7:], 'little')}
                else:
                    if not prev:
                        raise ValueError('Missing relative RTMP header')
                    state = dict(prev)
                    state.update(time=prev['time'] + stamp, delta=stamp)
                    if fmt == 1:
                        state.update(length=int.from_bytes(raw[3:6], 'big'), kind=raw[6])
                state.update(extended=extended, body=bytearray())
                if state['length'] > MAX_MESSAGE:
                    raise ValueError('RTMP message bound')
                self.states[csid] = state
            else:
                if not prev:
                    raise ValueError('Missing compressed RTMP context')
                state = prev
                if state['extended']:
                    await self.take(4)
                if not state['body']:
                    state['time'] += state['delta']
            remaining = state['length'] - len(state['body'])
            state['body'] += await self.take(min(self.size, remaining))
            if len(state['body']) == state['length']:
                result = Message(state['kind'], state['stream'], state['time'], bytes(state['body']))
                state['body'].clear()
                return result


class TelegramRTMPPublisher:
    """One bounded source-to-Telegram transport. Credentials remain in memory."""
    def __init__(self):
        self.writer = None
        self.reader = None
        self.stream = None
        self.video_messages = 0
        self.video_bytes = 0
        self.audio_messages = 0
        self.audio_bytes = 0
        self.publish_accepted = False
        self._window = 0
        self._acked = 0
        self.status_codes = []
        self._receive_task = None

    async def send(self, kind, data, stream=0, timestamp=0, csid=3):
        self.writer.write(chunks(kind, data, stream, timestamp, csid))
        await asyncio.wait_for(self.writer.drain(), 8)

    async def command(self, name, transaction, *args, stream=0):
        await self.send(20, b''.join(amf(v) for v in (name, transaction, *args)), stream)

    async def message(self, timeout=8):
        while True:
            m = await asyncio.wait_for(self.reader.next(), timeout)
            if self._window and self.reader.bytes_read - self._acked >= self._window:
                self._acked = self.reader.bytes_read
                await self.send(3, (self._acked & 0xffffffff).to_bytes(4, 'big'), csid=2)
            if m.kind == 1:
                if len(m.data) != 4 or not 1 <= int.from_bytes(m.data, 'big') <= 65536:
                    raise ValueError('RTMP chunk size bound')
                self.reader.size = int.from_bytes(m.data, 'big')
            elif m.kind == 5:
                if len(m.data) != 4:
                    raise ValueError('RTMP acknowledgement window')
                self._window = int.from_bytes(m.data, 'big')
            elif m.kind == 4:
                if m.data[:2] == b'\0\x06' and len(m.data) == 6:
                    await self.send(4, b'\0\x07' + m.data[2:], csid=2)
            elif m.kind in (17, 20):
                data = m.data[1:] if m.kind == 17 and m.data[:1] == b'\0' else m.data
                return unamf(data)
            elif m.kind not in (2, 3, 6, 18):
                raise ValueError('Unexpected publisher response type')

    async def wait_result(self, transaction):
        for _ in range(32):
            command = await self.message()
            if len(command) >= 2 and command[0] in ('_result', '_error') and command[1] == transaction:
                if command[0] == '_error':
                    raise RuntimeError('RTMP command rejected')
                return command
        raise ValueError('RTMP command count bound')

    async def connect(self, url, key):
        target = urlsplit(url)
        host = target.hostname or ''
        if (target.scheme not in ('rtmp', 'rtmps') or target.username or target.password or
                target.query or target.fragment or
                not any(host.endswith('.' + domain) for domain in ('t.me', 'telegram.org')) or
                not target.path.strip('/') or not key or len(key) > 4096):
            raise ValueError('Only API-issued Telegram RTMP endpoints are allowed')
        context = ssl.create_default_context() if target.scheme == 'rtmps' else None
        if context and not context.get_ca_certs() and Path('/etc/ssl/cert.pem').is_file():
            context.load_verify_locations('/etc/ssl/cert.pem')
        raw_reader, self.writer = await asyncio.wait_for(asyncio.open_connection(
            host, target.port or (443 if context else 1935), ssl=context), 10)
        first = bytes(8) + secrets.token_bytes(1528)
        self.writer.write(b'\x03' + first)
        await asyncio.wait_for(self.writer.drain(), 8)
        server = await asyncio.wait_for(raw_reader.readexactly(3073), 8)
        if server[0] != 3 or server[1537:1541] != first[:4] or server[1545:] != first[8:]:
            raise ValueError('Unsupported RTMP handshake')
        self.writer.write(server[1:1537])
        await asyncio.wait_for(self.writer.drain(), 8)
        self.reader = ChunkReader(raw_reader)
        await self.command('connect', 1, {
            'app': target.path.strip('/'), 'tcUrl': url.rstrip('/'),
            'flashVer': 'FMLE/3.0 (compatible; JSNOW bounded probe)',
            'fpad': False, 'capabilities': 15, 'audioCodecs': 0,
            'videoCodecs': 128, 'videoFunction': 1, 'objectEncoding': 0})
        await self.wait_result(1)
        await self.command('releaseStream', 2, None, key)
        await self.command('FCPublish', 3, None, key)
        await self.command('createStream', 4, None)
        created = await self.wait_result(4)
        if len(created) < 4 or type(created[3]) not in (int, float) or not 1 <= created[3] <= 64 or int(created[3]) != created[3]:
            raise ValueError('RTMP stream identity bound')
        self.stream = int(created[3])
        await self.command('publish', 5, None, key, 'live', stream=self.stream)
        for _ in range(32):
            command = await self.message()
            if command and command[0] == 'onStatus':
                info = command[-1]
                code = info.get('code') if isinstance(info, dict) else None
                if isinstance(code, str) and code.startswith('NetStream.') and len(code) <= 96:
                    self.status_codes.append(code)
                if code == 'NetStream.Publish.Start':
                    self.publish_accepted = True
                    self._receive_task = asyncio.create_task(self.receive_controls())
                    return
                raise RuntimeError('RTMP publishing rejected')
        raise ValueError('RTMP publishing acknowledgement bound')

    async def receive_controls(self):
        while True:
            command = await self.message(timeout=45)
            if command and command[0] in ('_error', 'onStatus'):
                raise RuntimeError('Unexpected RTMP state during publishing')

    def check(self):
        if self._receive_task and self._receive_task.done():
            self._receive_task.result()

    async def configure_video(self, parameter_sets, framerate=30, audio_config=None, width=128, height=48):
        self.check()
        sps, pps = parameter_sets
        if not (4 <= len(sps) <= 65535 and 1 <= len(pps) <= 65535):
            raise ValueError('AVC parameter bound')
        avcc = bytes((1,)) + sps[1:4] + b'\xff\xe1' + len(sps).to_bytes(2, 'big') + sps + b'\x01' + len(pps).to_bytes(2, 'big') + pps
        await self.send(18, amf('@setDataFrame') + amf('onMetaData') + amf_ecma({
            'width': width, 'height': height, 'framerate': framerate,
            'videocodecid': 7, 'hasVideo': True, 'hasAudio': audio_config is not None,
            'audiocodecid': 10 if audio_config else 0,
            'audiosamplerate': 48000 if audio_config else 0,
            'audiosamplesize': 16 if audio_config else 0,
            'audiochannels': 1 if audio_config else 0, 'stereo': False}), stream=self.stream)
        await self.send(9, b'\x17\0\0\0\0' + avcc, stream=self.stream, csid=8)
        if audio_config:
            await self.send(8, b'\xaf\0' + audio_config, stream=self.stream, csid=9)

    async def video(self, unit, timestamp=None):
        self.check()
        data = bytes((0x17 if unit.sequence == 0 else 0x27, 1, 0, 0, 0)) + unit.avcc_sample()
        if self.video_messages >= 361 or self.video_bytes + len(data) > 1048576:
            raise ValueError('Synthetic stream budget exceeded')
        await self.send(9, data, stream=self.stream,
                        timestamp=unit.sequence * 1000 // 30 if timestamp is None else timestamp, csid=8)
        self.video_messages += 1
        self.video_bytes += len(data)

    async def audio(self, packet, timestamp):
        self.check()
        if self.audio_messages >= 800 or self.audio_bytes + len(packet) > 65536:
            raise ValueError('Synthetic audio budget exceeded')
        await self.send(8, b'\xaf\x01' + packet, stream=self.stream, timestamp=timestamp, csid=9)
        self.audio_messages += 1
        self.audio_bytes += len(packet)

    async def close(self):
        if self._receive_task:
            self._receive_task.cancel()
            try:
                await self._receive_task
            except (asyncio.CancelledError, Exception):
                pass
        if self.writer:
            self.writer.close()
            try:
                await asyncio.wait_for(self.writer.wait_closed(), 3)
            except (TimeoutError, OSError):
                pass
