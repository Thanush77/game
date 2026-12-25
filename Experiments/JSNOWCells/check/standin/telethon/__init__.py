"""Stands in for Telethon in check/tg_send_test.py: the few calls that saltline_telegram.py makes, with a folder ($STANDIN) in place of Saved Messages. No network at all.
A message lies in the folder's messages.json in the form in which TDLib shows it to the phone, its bytes in a file beside it, so that check/store_test.swift can look at the very same
messages with the phone's own code. $STANDIN/faults.json says what is to go wrong (counted within one run); calls.json tells what was asked."""
import asyncio, json, os
from pathlib import Path
from . import errors
from .tl import types
from .tl.functions import upload

AT = Path(os.environ['STANDIN'])


class Document:
    def __init__(self, n, size): self.id = n; self.size = size


class Message:
    def __init__(self, j):
        c = j['content']; self.id = j['id'] >> 20; self.message = (c.get('caption') or {}).get('text', ''); d = c.get('document'); self.document = Document(d['document']['id'], d['document']['size']) if d else None


class Download:
    """(as Telethon's RequestIter: __aiter__ begins, __anext__ gives the next piece)"""
    def __init__(self, client, doc, size): self.c = client; self.d = doc; self.n = size
    def __aiter__(self): self.data = (AT / f'{self.d.id}.bin').read_bytes(); self.at = 0; return self
    async def __anext__(self):
        self.c.fault('download'); await asyncio.sleep(0); d = self.data[self.at:self.at + self.n]; self.at += self.n
        if not d: raise StopAsyncIteration
        return memoryview(d)


class TelegramClient:
    def __init__(self, session, api_id, api_hash):
        assert Path(session).exists() and isinstance(api_id, int) and isinstance(api_hash, str); self.on = False; self.parts = {}; self.under = 0; f = AT / 'faults.json'
        self.wrong = json.loads(f.read_text()) if f.exists() else {}; self.calls = dict(part=0, send=0, download=0, look=0, most=0)

    def messages(self): f = AT / 'messages.json'; return json.loads(f.read_text()) if f.exists() else []
    def note(self): (AT / 'calls.json').write_text(json.dumps(self.calls))

    def fault(self, kind):
        """faults.json: {"part": {"5": "flood 3", "9-": "line"}}: at the fifth part ..., from the ninth on ..."""
        self.calls[kind] += 1; k = self.calls[kind]; self.note()
        if not self.on: raise ConnectionError('Cannot send requests while disconnected')
        for at, what in self.wrong.get(kind, {}).items():
            if k == int(at.rstrip('-')) or at.endswith('-') and k >= int(at[:-1]):
                word, _, n = what.partition(' ')
                if word == 'flood': raise errors.FloodWaitError(int(n))
                if word == 'premium': raise errors.RPCError(420, f'FLOOD_PREMIUM_WAIT_{n}')
                if word == 'line': self.on = False; raise ConnectionError('Connection to Telegram failed for +911234567890')
                if word == 'stop': (Path(n) / 'TG_STOP').touch()
                if word == 'refuse': raise errors.RPCError(400, n)
                if word in ('forget', 'lose', 'spoil'): return word
        return ''

    async def connect(self): self.on = 'connect' not in self.wrong; assert self.on or self.wrong['connect']; 
    def is_connected(self): return self.on
    async def is_user_authorized(self): return not self.wrong.get('signedOut')
    async def disconnect(self): self.on = False

    async def __call__(self, r):
        self.under += 1; self.calls['most'] = max(self.calls['most'], self.under)
        try:
            await asyncio.sleep(0.001); did = self.fault('part'); assert isinstance(r.bytes, bytes) and 0 < len(r.bytes) <= 512 * 1024
            if did != 'forget': self.parts.setdefault(r.file_id, {})[r.file_part] = (r.bytes, getattr(r, 'file_total_parts', None))
            return True
        finally: self.under -= 1

    async def send_file(self, entity, file, *, caption=None, force_document=False, attributes=None, parse_mode=()):
        assert entity == 'me' and force_document and parse_mode is None and isinstance(file, (types.InputFile, types.InputFileBig)); did = self.fault('send'); got = self.parts.get(file.id, {}); big = isinstance(file, types.InputFileBig)
        for k in range(file.parts):
            if k not in got: raise errors.RPCError(400, f'FILE_PART_{k}_MISSING')
            assert (got[k][1] == file.parts) if big else got[k][1] is None; assert k == file.parts - 1 or len(got[k][0]) == 512 * 1024
        data = b''.join(got[k][0] for k in range(file.parts)); assert big == (len(data) > 10 << 20) and attributes[0].file_name == file.name
        if did == 'spoil': data = data[:1000] + bytes([data[1000] ^ 1]) + data[1001:]
        all_ = self.messages(); n = 1 + max([m['content']['document']['document']['id'] for m in all_ if m['content']['@type'] == 'messageDocument'], default=0); (AT / f'{n}.bin').write_bytes(data)
        all_.append({'@type': 'message', 'id': (len(all_) + 1) << 20, 'content': {'@type': 'messageDocument', 'caption': {'@type': 'formattedText', 'text': caption, 'entities': []},
                     'document': {'@type': 'document', 'file_name': file.name, 'mime_type': 'application/octet-stream', 'document': {'@type': 'file', 'id': n, 'size': len(data)}}}})
        (AT / 'messages.json').write_text(json.dumps(all_, ensure_ascii=False)); del self.parts[file.id]
        if did == 'lose': self.on = False; raise ConnectionError('the answer was lost')
        return Message(all_[-1])

    def iter_messages(self, entity, limit=None, *, filter=None):
        assert entity == 'me' and isinstance(filter, types.InputMessagesFilterDocument)
        async def go():
            self.fault('look')
            for m in [m for m in reversed(self.messages()) if m['content']['@type'] == 'messageDocument'][:limit]: yield Message(m)
        return go()

    def iter_download(self, file, *, request_size=512 * 1024): assert isinstance(file, Document); return Download(self, file, request_size)
