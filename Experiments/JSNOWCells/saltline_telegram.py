#!/usr/bin/env python3
"""SALTLINE and Telegram, from the Mac (no phone), through the Mac's own signed-in Telegram session.

  saltline_telegram.py                    is the session signed in? Nothing is sent, read or listed. (lane file TG_CHECK) -> Reports/local/saltline-lane/tg-status.json
  saltline_telegram.py plan  STREAM       checks every file of the level folder against the list and cuts the packs in thought; Telegram is not touched
  saltline_telegram.py send  STREAM       all packs of the game into Saved Messages, the list last, then the check below (lane file TG_SEND, see run_saltline.sh)
  saltline_telegram.py check STREAM       is every pack of the newest list there with its size, and does a pack taken by chance come back as it went?
      --list FILE     the list to go by (default: store/<level>.json.gz)      --minutes N   ends after N minutes (0: no limit); the next run goes on from there
      --fetch N|all   how many packs the check fetches back (default 1)
  state: Reports/local/saltline-lane/tg-send.json, also while it runs; a file TG_STOP in that folder ends it at once, cleanly
  ends with 0 done | 3 stopped or out of time | 4 something is missing or damaged in Telegram | 5 the files on the Mac are not the list's (nothing was sent)
            6 not signed in | 7 Telegram or the network gave up | 8 another one is running

The packs are those of Sources/Store.swift, so the phone's app finds and takes them: files in the order small, car, playback, ring and by name, laid end to end in each
group, cut every 64 MB; the caption "HALLOW · <level>.store/<first 24 of the pack's sha256>.pack" is all that the phone looks at. What is there with its name and size is
not sent again. Everything is streamed out of the files: no pack ever lies on the disk. It writes to Saved Messages alone, looks at no other chat, deletes nothing, never
asks for a code, and prints no name, number, key or message. Runs with the Python of the October test folder (it has Telethon), on a copy of that folder's session.
"""
import argparse, asyncio, contextlib, fcntl, hashlib, json, os, plistlib, random, re, shutil, signal, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import saltline_store as store

ROOT = Path(__file__).resolve().parents[2]; LANE = ROOT / 'Reports/local/saltline-lane'
OLD = ROOT / 'Reports/local/webkit-memory-20261014/game 2/halo_dev.session'
OWN = ROOT / 'Reports/local/saltline-telegram'
MARK = 'HALLOW \u00b7 '                     # (Telegram.swift: the caption's beginning)
PART = 512 * 1024; ABREAST = 3; BIG = 10 << 20
WAITS = float(os.environ.get('SALTLINE_TEST_WAITS', 1))          # (the test does not want to wait)


class Halt(Exception): pass                 # asked to stop, or out of time
class Fault(Exception):
    def __init__(self, text, code): super().__init__(text); self.code = code


def plain(e):
    """An error in words without anything of the account's: long numbers and long strings of letters and digits are left out."""
    t = re.sub(r'\+?\d{7,}|[0-9a-fA-F]{16,}', '...', str(e)); return (type(e).__name__ + ': ' + t)[:200]


# ---- the running state
class State:
    def __init__(self, mode, minutes=0):
        self.began = time.time(); self.until = self.began + minutes * 60 if minutes else None; self.halted = ''; self.last = 0.0
        self.d = dict(mode=mode, stage='starting', startedUTC=self.now(), packs=0, packsThere=0, packsSentNow=0, bytes=0, bytesThere=0, bytesSentNow=0, MBps=0, minutesLeft=None, waitedForTelegram=0, listThere=False, error='')

    @staticmethod
    def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')

    def put(self, **k):
        self.d.update(k); self.d['updatedUTC'] = self.now(); self.d['minutes'] = round((time.time() - self.began) / 60, 1); self.last = time.time()
        LANE.mkdir(parents=True, exist_ok=True); t = LANE / 'tg-send.json.part'; t.write_text(json.dumps(self.d, indent=1) + '\n'); os.replace(t, LANE / 'tg-send.json')

    def tick(self):
        if time.time() - self.last > 10: self.put()

    def stop(self):
        """Raises once it is time to end. The file is laid aside, so that the next run is not stopped by it."""
        f = LANE / 'TG_STOP'
        if not self.halted and f.exists(): os.replace(f, LANE / 'TG_STOP.done'); self.halted = 'stopped by TG_STOP'
        if self.halted: raise Halt(self.halted)

    def late(self, ahead=0.0):
        if self.until and time.time() + ahead > self.until: raise Halt('the time is up')


def say(*a): print(datetime.now().strftime('%H:%M:%S'), *a, flush=True)


# ---- the packs: the same as SLFiles.cuts, SLFiles.spans and SLCourier.send
class Pack:
    def __init__(self, group, offset, size, spans): self.group = group; self.offset = offset; self.bytes = size; self.spans = spans; self.sha = ''; self.name = ''


def cut(lst):
    size = lst['packBytes']; packs = []
    for g in store.GROUPS:
        at = 0; mine = []
        for path, n in sorted(((f[0], f[1]) for f in lst['files'] if store.group(f[0]) == g), key=lambda f: f[0].encode()):
            start = 0
            while start < n:                 # (a file of no bytes lies in no pack)
                if not mine or mine[-1].bytes == size: mine.append(Pack(g, at, 0, []))
                p = mine[-1]; k = min(n - start, size - p.bytes); p.spans.append((path, start, k)); p.bytes += k; start += k; at += k
        packs += mine
    return packs


def pieces(stream, spans, size):
    """The bytes of some spans, in pieces of `size` (the last one shorter)."""
    have = bytearray()
    for path, start, n in spans:
        while n:
            try:
                with open(stream / path, 'rb') as f: f.seek(start); d = f.read(min(n, size - len(have)))
            except OSError: d = b''
            if not d: raise Fault(f'{path} has changed while it was read; that pack was not put into Telegram', 5)
            have += d; n -= len(d); start += len(d)
            if len(have) == size: yield bytes(have); have.clear()
    if have: yield bytes(have)


def verify(stream, lst, st):
    """Every file against the list (size, then sha256) and, in the same reading, every pack's sha256 and name. Anything wrong: nothing is sent."""
    if lst.get('format') != 'saltline-store-1' or lst['packBytes'] <= 0: raise Fault('this is not a list of the store', 5)
    odd = [f[0] for f in lst['files'] if store.group(f[0]) is None]
    if odd: raise Fault(f'the list names a file that is none of the game\'s: {odd[0]}', 5)
    if 'playback/index.json' not in {f[0] for f in lst['files']}: raise Fault('the list has no pictures of the coast', 5)
    def refuse(bad): raise Fault(f'{len(bad)} of {len(lst["files"])} files are missing or not the list\'s, for example {bad[0][0]} ({bad[0][1]}). Nothing was sent.', 5)
    bad = store.check(stream, lst, deep=False)
    if bad: refuse(bad)
    want = {f[0]: f[2] for f in lst['files']}; packs = cut(lst); total = sum(p.bytes for p in packs); done = 0
    st.put(stage='checking the files on the Mac', packs=len(packs), bytes=total); t0 = time.time(); inside = {}
    for f in lst['files']:
        if f[1] == 0 and f[2] != hashlib.sha256().hexdigest(): bad.append((f[0], 'different inside'))
    for p in packs:
        h = hashlib.sha256()
        for path, start, n in p.spans:
            if start == 0: inside[path] = hashlib.sha256()
            for d in pieces(stream, [(path, start, n)], 1 << 20): h.update(d); inside[path].update(d)
            if start + n == os.path.getsize(stream / path) and inside.pop(path).hexdigest() != want[path]: bad.append((path, 'different inside'))
        p.sha = h.hexdigest(); p.name = f'{lst["level"]}.store/{p.sha[:24]}.pack'; done += p.bytes; st.stop(); st.late(); st.d['checked'] = done; st.tick()
    if bad: refuse(bad)
    say(f'all {len(lst["files"])} files are the list\'s ({total / 1e9:.2f} GB, {len(packs)} packs, looked through in {time.time() - t0:.0f} s)'); return packs


def list_text(lst, packs):
    """The list as SLFiles.write makes it, byte for byte, so that the phone sending the same game sends nothing at all."""
    files = [[f[0], f[1], f[2]] for f in sorted(lst['files'], key=lambda f: store.order(f[0]))]
    rows = [dict(bytes=p.bytes, group=p.group, name=p.name, offset=p.offset, sha256=p.sha) for p in packs]
    return json.dumps(dict(files=files, format='saltline-store-1', level=lst['level'], packBytes=lst['packBytes'], packs=rows), separators=(',', ':'), ensure_ascii=False).replace('/', '\\/').encode()


# ---- Telegram
class Saved:
    """Saved Messages, and nothing else."""
    def __init__(self, client, st): self.c = client; self.st = st; self.lock = asyncio.Lock()

    @staticmethod
    def flood(e):
        """The seconds Telegram asks to wait, or None."""
        s = getattr(e, 'seconds', None)
        if isinstance(s, (int, float)): return float(s)
        m = re.search(r'WAIT_(\d+)', str(getattr(e, 'message', '')) + ' ' + str(e)); return float(m.group(1)) if m else None

    @staticmethod
    def passing(e):
        """A fault of the way there (or a hiccup on Telegram's side): worth another try."""
        code = getattr(e, 'code', None); return isinstance(e, (ConnectionError, OSError, asyncio.TimeoutError, TimeoutError, asyncio.IncompleteReadError)) or (isinstance(code, int) and (code >= 500 or code < 0))

    async def pause(self, s):
        end = time.time() + s * WAITS
        while True:
            self.st.stop(); self.st.tick(); left = end - time.time()
            if left <= 0: return
            await asyncio.sleep(min(2, left))

    async def call(self, make, seconds=180, tries=12):
        """One question to Telegram, asked again after a wait it orders, a lost line or its own hiccup. Another refusal goes up."""
        bad = 0
        while True:
            self.st.stop()
            try: return await asyncio.wait_for(make(), seconds)
            except Exception as e:
                w = self.flood(e)
                if w is not None:
                    self.st.late(w); self.st.d['waitedForTelegram'] += int(w)
                    if w >= 20: say(f'Telegram asks for a wait of {w:.0f} s')
                    await self.pause(w + 1); continue
                if not self.passing(e): raise
                bad += 1; self.st.put(error=plain(e))
                if bad >= tries: raise Fault('no line to Telegram: ' + plain(e), 7)
                self.st.late(); await self.pause(min(300, 5 * 2 ** bad))
                async with self.lock:
                    if not self.c.is_connected():
                        with contextlib.suppress(Exception): await asyncio.wait_for(self.c.connect(), 60)

    async def names(self, prefix, limit=None):
        """name: (bytes, message), as TelegramLink.kept finds them: documents by their caption, the newest of a name counts."""
        from telethon.tl.types import InputMessagesFilterDocument
        async def look():
            found = {}
            async for m in self.c.iter_messages('me', limit=limit, filter=InputMessagesFilterDocument()):
                self.st.stop(); self.st.tick(); text = m.message or ''; doc = getattr(m, 'document', None)
                if doc is not None and text.startswith(MARK + prefix): found.setdefault(text[len(MARK):], (doc.size, m))
            return found
        return await self.call(look, 1800)

    async def put(self, name, size, parts):
        """One document out of pieces of 512 KB, at most three under way; the sha256 of what went."""
        from telethon.tl.functions.upload import SaveBigFilePartRequest, SaveFilePartRequest
        from telethon.tl.types import DocumentAttributeFilename, InputFile, InputFileBig
        key = int.from_bytes(os.urandom(8), 'big', signed=True); count = (size + PART - 1) // PART; big = size > BIG; h = hashlib.sha256(); m5 = hashlib.md5(); going = set(); file = name.rsplit('/', 1)[-1]
        async def one(k, d):
            ok = await self.call(lambda: self.c(SaveBigFilePartRequest(key, k, count, d) if big else SaveFilePartRequest(key, k, d)))
            if not ok: raise ConnectionError('a part was not taken')
            self.st.d['bytesSentNow'] += len(d); self.st.tick()
        try:
            k = 0
            for d in parts:
                self.st.stop(); h.update(d); m5.update(d)
                if len(going) >= ABREAST:
                    done, going = await asyncio.wait(going, return_when=asyncio.FIRST_COMPLETED)
                    for t in done: t.result()
                going.add(asyncio.ensure_future(one(k, d))); k += 1
            while going:
                done, going = await asyncio.wait(going, return_when=asyncio.FIRST_COMPLETED)
                for t in done: t.result()
        finally:
            for t in going: t.cancel()
            if going: await asyncio.gather(*going, return_exceptions=True)
        if k != count or not name.endswith('.json') and not h.hexdigest().startswith(file[:24]): raise Fault('a file has changed on the Mac while it was sent; that pack was not put into Telegram', 5)
        handle = InputFileBig(key, count, file) if big else InputFile(key, count, file, m5.hexdigest()); again = [False]
        async def send():
            if again[0]:          # (the line broke while Telegram was answering: it may have taken it)
                have = await self.names(name, limit=30)
                if name in have and have[name][0] == size: return have[name][1]
            again[0] = True
            return await self.c.send_file('me', handle, caption=MARK + name, parse_mode=None, force_document=True, attributes=[DocumentAttributeFilename(file)])
        m = await self.call(send); doc = getattr(m, 'document', None)
        if doc is None or doc.size != size or (m.message or '') != MARK + name: raise ConnectionError('what Telegram holds is not what was sent')

    async def back(self, m, size):
        """A document's bytes, piece by piece: (bytes, sha256), the bytes only for small ones."""
        async def fetch():
            h = hashlib.sha256(); n = 0; keep = bytearray(); it = self.c.iter_download(m.document, request_size=PART).__aiter__()
            while True:
                self.st.stop(); self.st.tick()
                try: d = await asyncio.wait_for(it.__anext__(), 120)
                except StopAsyncIteration: break
                h.update(d); n += len(d)
                if size <= 32 << 20: keep += d
            if n != size: raise ConnectionError('it ended too early')
            return bytes(keep), h.hexdigest()
        return await self.call(fetch, 7200, 5)


@contextlib.asynccontextmanager
async def signed_in(st):
    """The client on our own copy of the session. Not signed in: says so and ends; no code is ever asked for."""
    from telethon import TelegramClient
    OWN.mkdir(parents=True, exist_ok=True); OWN.chmod(0o700); mine = OWN / 'saltline.session'
    if not mine.exists():
        if not OLD.exists(): raise Fault('no Telegram session on this Mac', 6)
        shutil.copy2(OLD, mine); mine.chmod(0o600)
    with open(ROOT / 'Reports/local/TelegramConfig.plist', 'rb') as f: cfg = plistlib.load(f)
    c = TelegramClient(str(mine), int(cfg['api_id']), cfg['api_hash'])
    try:
        ok = False
        for k in range(5):
            try: await asyncio.wait_for(c.connect(), 40); ok = bool(await asyncio.wait_for(c.is_user_authorized(), 40)); break
            except Exception as e:
                if k == 4 or not Saved.passing(e): raise
                st.stop(); await asyncio.sleep(10 * WAITS)
        st.d['signedIn'] = ok
        if not ok: raise Fault('the Mac\'s Telegram session is not signed in. Nothing was sent.', 6)
        yield c
    finally:
        with contextlib.suppress(Exception): await asyncio.wait_for(c.disconnect(), 20)


def lists(have, prefix): return sorted(n for n in have if n.startswith(prefix + 'list-') and n.endswith('.json'))          # (SLCourier.newest: the last one counts)


def damaged(prefix, change=None):
    """Packs that came back wrong in a check: they are sent again though name and size are right (the phone takes the newest of a name)."""
    f = LANE / 'tg-damaged.json'
    try: bad = set(json.loads(f.read_text()))
    except Exception: bad = set()
    if change is not None: bad = change(bad); f.write_text(json.dumps(sorted(bad)))
    return {n for n in bad if n.startswith(prefix)}


async def send(st, saved, stream, lst, packs):
    prefix = lst['level'] + '.store/'; st.put(stage='looking at what is there'); have = await saved.names(prefix); bad = damaged(prefix)
    todo = [p for p in packs if p.name in bad or have.get(p.name, (None,))[0] != p.bytes]; there = [p for p in packs if p not in todo]; need = sum(p.bytes for p in todo)
    st.put(stage='sending', packsThere=len(there), bytesThere=sum(p.bytes for p in there)); say(f'{len(there)} of {len(packs)} packs are in Saved Messages already; to send: {len(todo)}, {need / 1e9:.2f} GB')
    t0 = time.time(); done = 0
    for k, p in enumerate(todo):
        st.stop(); t1 = time.time()
        if k: st.late((t1 - t0) / k * 0.5)          # (a pack is not begun when there is no time for half of it)
        else: st.late()
        for attempt in range(4):
            try: await saved.put(p.name, p.bytes, pieces(stream, p.spans, PART)); break
            except (Halt, Fault): raise
            except Exception as e:          # (a part got lost on the way, or an answer that is no line's fault: the whole pack once more)
                say(f'pack {packs.index(p) + 1} did not go through: {plain(e)}'); st.put(error=plain(e))
                if attempt == 3: raise Fault('Telegram did not take a pack: ' + plain(e), 7)
                await saved.pause(20 * (attempt + 1))
        damaged(prefix, lambda b: b - {p.name}); done += p.bytes; now = time.time(); rate = done / max(0.001, now - t0); left = (need - done) / rate / 60
        st.put(packsThere=st.d['packsThere'] + 1, bytesThere=st.d['bytesThere'] + p.bytes, packsSentNow=k + 1, MBps=round(rate / 1e6, 2), minutesLeft=round(left, 1), error='')
        say(f'pack {packs.index(p) + 1} of {len(packs)} ({p.group}): {p.bytes / 1e6:.1f} MB in {now - t1:.0f} s, {p.bytes / 1e6 / max(0.001, now - t1):.1f} MB/s; {st.d["bytesThere"] / 1e9:.2f} of {st.d["bytes"] / 1e9:.2f} GB there, about {left:.0f} min left')
    st.put(stage='the list'); have = await saved.names(prefix); gone = [p for p in packs if have.get(p.name, (None,))[0] != p.bytes]
    if gone: raise Fault(f'{len(gone)} packs are not in Saved Messages after all; the list was not sent', 4)
    text = list_text(lst, packs); mark = hashlib.sha256(text).hexdigest()[:12]; old = lists(have, prefix)
    if old and old[-1].endswith(f'-{mark}.json') and have[old[-1]][0] == len(text): say('the list is there already')
    else:
        t = datetime.now(timezone.utc).replace(tzinfo=None)
        with contextlib.suppress(Exception): t = max(t, datetime.strptime(old[-1][len(prefix) + 5:][:14], '%Y%m%d%H%M%S') + timedelta(seconds=1))          # (the newest by its name, whatever another clock says)
        await saved.put(f'{prefix}list-{t:%Y%m%d%H%M%S}-{mark}.json', len(text), (text[k:k + PART] for k in range(0, len(text), PART))); say('the list is in Saved Messages')
    st.put(listThere=True)


async def look(st, saved, lst, packs, fetch):
    """What the phone will find: the newest list, every pack with its size, and some packs fetched back. packs: as cut on the Mac, or None."""
    st.put(stage='checking what Telegram holds'); prefix = lst['level'] + '.store/'; have = await saved.names(prefix); names = lists(have, prefix)
    if not names: raise Fault('there is no list of SALTLINE in Saved Messages', 4)
    size, m = have[names[-1]]; text, sha = await saved.back(m, size)
    if sha[:12] != names[-1][:-5][-12:]: raise Fault('the list in Saved Messages is damaged', 4)
    d = json.loads(text); there = d['packs']; mine = {(f[0], f[1], f[2]) for f in lst['files']}; same = d['level'] == lst['level'] and {tuple(f) for f in d['files']} == mine
    if packs is not None and [(p.name, p.group, p.offset, p.bytes, p.sha) for p in packs] != [(p['name'], p['group'], p['offset'], p['bytes'], p['sha256']) for p in there]: same = False
    gone = [k + 1 for k, p in enumerate(there) if have.get(p['name'], (None,))[0] != p['bytes']]
    st.put(listThere=True, listIsTheMacs=same, packs=len(there), packsThere=len(there) - len(gone), bytes=sum(p['bytes'] for p in there), packsMissing=len(gone))
    if gone or not there: raise Fault(f'{len(gone)} of {len(there)} packs are missing or have the wrong size (pack {gone[:5]})', 4)
    say(f'the newest list names {len(d["files"])} files and {len(there)} packs, all there with their sizes; ' + ('it is the list on the Mac' if same else 'IT IS NOT THE LIST ON THE MAC'))
    tried = random.SystemRandom().sample(there, len(there) if fetch == 'all' else min(int(fetch), len(there))); wrong = []
    for p in tried:
        t0 = time.time(); _, sha = await saved.back(have[p['name']][1], p['bytes']); ok = sha == p['sha256']; s = max(0.001, time.time() - t0)
        say(f'pack {there.index(p) + 1} fetched back, {p["bytes"] / 1e6:.1f} MB at {p["bytes"] / 1e6 / s:.1f} MB/s: ' + ('the same by sha256' if ok else 'DAMAGED'))
        if not ok: wrong.append(p['name'])
    st.put(packsFetchedBack=len(tried), packsDamaged=len(wrong))
    if wrong: damaged(prefix, lambda b: b | set(wrong)); raise Fault(f'{len(wrong)} packs came back damaged; the next sending replaces them', 4)
    if not same: raise Fault('Telegram holds another version of SALTLINE than the list on the Mac', 4)


def alone():
    """One at a time: two on the same session file would lock each other out. The lock goes with the process."""
    LANE.mkdir(parents=True, exist_ok=True); f = open(LANE / 'tg-send.lock', 'w')
    try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); return f
    except OSError: f.close(); return None


async def run(a):
    st = State(a.mode, a.minutes); code = 7; lock = alone()
    if lock is None: say('another one is running (tg-send.lock)'); return 8          # (its state file is left alone)
    def end(*_): st.halted = st.halted or 'stopped by a signal'
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP): signal.signal(s, end)
    try:
        st.put(); stream = Path(a.stream).resolve(); lst = store.read_list(a.list, stream.name.replace('.stream', ''))
        if lst.get('level') != stream.name.replace('.stream', ''): raise Fault('the list is of another level', 5)
        packs = verify(stream, lst, st) if a.mode != 'check' else None
        if a.mode != 'plan':
            async with signed_in(st) as c:
                saved = Saved(c, st)
                if a.mode == 'check': await look(st, saved, lst, None, a.fetch)
                for k in range(2 if a.mode == 'send' else 0):
                    await send(st, saved, stream, lst, packs)
                    try: await look(st, saved, lst, packs, a.fetch); break
                    except Fault as e:
                        if e.code != 4 or k: raise
                        say(str(e))          # (once more: only what is damaged or missing goes)
        st.put(stage='done', minutesLeft=0, error=''); say('DONE'); code = 0
    except Halt as e: st.put(stage='stopped', error=str(e)); say(f'{e}; the next run goes on from here'); code = 3
    except Fault as e: st.put(stage='error', error=str(e)); say('ENDED:', e); code = e.code
    except Exception as e: st.put(stage='error', error=plain(e)); say('ENDED:', plain(e)); code = 7
    return code


async def ask():
    st = {'checkedUTC': State.now(), 'signedIn': False}
    lock = alone()
    try:
        if lock is None: raise Fault('a sending is under way (tg-send.json tells how far)', 8)
        async with signed_in(State('ask')): st['signedIn'] = True
    except Fault as e:
        if 'not signed in' not in str(e): st['error'] = str(e)
    except Exception as e: st['error'] = plain(e)
    LANE.mkdir(parents=True, exist_ok=True); (LANE / 'tg-status.json').write_text(json.dumps(st, indent=1) + '\n'); print('telegram signed in:', st['signedIn'], st.get('error', '')); return 0


if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit(asyncio.run(ask()))
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); q.add_argument('mode', choices=('plan', 'send', 'check')); q.add_argument('stream')
    q.add_argument('--list'); q.add_argument('--minutes', type=float, default=0); q.add_argument('--fetch', default='1'); sys.exit(asyncio.run(run(q.parse_args())))
