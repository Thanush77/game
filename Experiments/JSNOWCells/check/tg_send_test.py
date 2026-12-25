"""Runs saltline_telegram.py as the Mac will, on a small made-up level, with check/standin in Telethon's place: no network, no account.
usage: tg_send_test.py LEVELFOLDER OUT     OUT/telegram then holds what "Saved Messages" got (store_test.swift reads it), OUT/list.json the list it was sent by"""
import gzip, hashlib, json, os, shutil, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; CELLS = HERE.parent; level = Path(sys.argv[1]).resolve(); out = Path(sys.argv[2]).resolve(); sys.path.insert(0, str(CELLS)); import saltline_store
NAME = level.name.replace('.stream', ''); tree = out / 'tree'; cells = tree / 'Experiments/JSNOWCells'; local = tree / 'Reports/local'; lane = local / 'saltline-lane'; stream = local / 'saltline-small' / level.name
cells.mkdir(parents=True); lane.mkdir(parents=True); [shutil.copy2(CELLS / f, cells) for f in ('saltline_telegram.py', 'saltline_store.py', 'run_saltline.sh')]; shutil.copytree(level, stream)
(local / 'TelegramConfig.plist').write_text('<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict><key>api_id</key><integer>1</integer><key>api_hash</key><string>none</string></dict></plist>')
old = local / 'webkit-memory-20261014/game 2'; old.mkdir(parents=True); (old / 'halo_dev.session').write_text('none')
subprocess.run([sys.executable, '-B', cells / 'saltline_store.py', 'list', stream, out / 'list.json'], check=True, stdout=subprocess.DEVNULL); lst = json.loads((out / 'list.json').read_text())
def packs_of(n, name): d = dict(lst, packBytes=n); (out / name).write_text(json.dumps(d)); return out / name
one = packs_of(1 << 20, 'list.json'); failed = 0; logs = ''


def check(ok, what):
    global failed; print('ok      ' if ok else 'FAILED  ', what); failed += not ok


def run(at, *words, faults=None, lst=one):
    """(what it ended with, its lines, its state, what Telegram was asked)"""
    global logs; at.mkdir(exist_ok=True); (at / 'faults.json').write_text(json.dumps(faults or {})); (at / 'calls.json').unlink(missing_ok=True); (lane / 'tg-send.json').unlink(missing_ok=True)
    r = subprocess.run([sys.executable, '-B', cells / 'saltline_telegram.py', words[0], stream, '--list', lst, *words[1:]], capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': str(HERE / 'standin'), 'STANDIN': str(at), 'SALTLINE_TEST_WAITS': '0.001'})
    logs += r.stdout + r.stderr; st = json.loads((lane / 'tg-send.json').read_text()); calls = json.loads((at / 'calls.json').read_text()) if (at / 'calls.json').exists() else {}
    if 'Traceback' in r.stderr or r.returncode not in (0, 3, 4, 5, 6, 7): print(r.stderr)
    return r.returncode, r.stdout, st, calls
def held(at): return json.loads((at / 'messages.json').read_text()) if (at / 'messages.json').exists() else []
def names(at): return [m['content']['caption']['text'] for m in held(at) if m['content']['@type'] == 'messageDocument' and f'{NAME}.store/' in m['content']['caption']['text']]


a = out / 'telegram'; a.mkdir()
# what else lies in Saved Messages: another document, a text, a pack of another level
(a / '1.bin').write_bytes(b'x'); (a / '2.bin').write_bytes(b'y'); before = [{'@type': 'message', 'id': k + 1 << 20, 'content': c} for k, c in enumerate([
    {'@type': 'messageDocument', 'caption': {'text': 'my own papers'}, 'document': {'document': {'id': 1, 'size': 1}}}, {'@type': 'messageText', 'text': {'text': f'HALLOW · {NAME}.store/x'}},
    {'@type': 'messageDocument', 'caption': {'text': 'HALLOW · saltlineother.store/000000000000000000000000.pack'}, 'document': {'document': {'id': 2, 'size': 1}}}])]
(a / 'messages.json').write_text(json.dumps(before))
code, text, st, calls = run(a, 'plan'); total = st['packs']; size = sum(f[1] for f in lst['files']); check(code == 0 and total >= 26 and st['bytes'] == size and not calls, f'plan: {total} packs, {size} bytes; Telegram was not touched')

# files that are wrong
f = stream / 'playback/v540300.astc'; good = f.read_bytes(); f.write_bytes(good[:-1] + bytes([good[-1] ^ 1])); code, text, st, calls = run(a, 'send'); check(code == 5 and not calls and 'v540300' in st['error'] and held(a) == before, 'one bit wrong in one file: it stops, Telegram not touched')
f.unlink(); code, text, st, calls = run(a, 'send'); check(code == 5 and not calls and 'missing' in st['error'], 'a missing file: the same'); f.write_bytes(good)

# not signed in; no session
code, text, st, calls = run(a, 'send', faults={'signedOut': 1}); check(code == 6 and held(a) == before and 'not signed in' in st['error'], 'not signed in: it says so and ends')

import fcntl
with open(lane / 'tg-send.lock', 'w') as other: fcntl.flock(other, fcntl.LOCK_EX); r = subprocess.run([sys.executable, '-B', cells / 'saltline_telegram.py', 'send', stream, '--list', one], capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': str(HERE / 'standin'), 'STANDIN': str(a)}); check(r.returncode == 8 and held(a) == before, 'another one is running: this one ends')
r = subprocess.run([sys.executable, '-B', cells / 'saltline_telegram.py'], capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': str(HERE / 'standin'), 'STANDIN': str(a)}); check(json.loads((lane / 'tg-status.json').read_text())['signedIn'] is (not json.loads((a / 'faults.json').read_text())), 'TG_CHECK as before'); print(r.stdout.strip())

# broken off, stopped, and gone on
code, text, st, calls = run(a, 'send', faults={'part': {'11': 'flood 3', '12': 'premium 7', '14': 'forget'}, 'send': {'4': 'lose', '7-': 'line'}}); n1 = len(names(a))
check(code == 7 and n1 == 5 and len(set(names(a))) == n1 and st['waitedForTelegram'] == 10 and 'no line' in st['error'], f'the line goes for good after {n1} packs: it gives up and says so; both kinds of flood waits kept, a lost part sent again, a lost answer makes no second message')
check(not any('list-' in n for n in names(a)), 'no list while packs are missing'); check('9112345' not in logs, 'a number in an error is not printed')
code, text, st, calls = run(a, 'send', faults={'part': {'9': 'stop ' + str(lane)}}); n2 = len(names(a)); check(code == 3 and n1 <= n2 < total and st['stage'] == 'stopped' and (lane / 'TG_STOP.done').exists() and not (lane / 'TG_STOP').exists(), f'TG_STOP: it stops cleanly ({n2} packs there)')
code, text, st, calls = run(a, 'send', '--minutes', '0.00001'); check(code == 3 and len(names(a)) == n2, 'the time is up: it stops')
code, text, st, calls = run(a, 'send'); have = names(a); packs = [n for n in have if n.endswith('.pack')]; check(code == 0 and calls['send'] == total - n2 + 1 and len(packs) == total == len(set(packs)) and st['stage'] == 'done', f'the next run sends only the {total - n2} missing packs and the list')
check('list-' in have[-1] and sum('list-' in n for n in have) == 1, 'one list, and it went last'); check(calls['most'] <= 3, f'at most {calls["most"]} parts under way at once')
check(st['packsThere'] == total and st['listIsTheMacs'] and st['packsFetchedBack'] == 1 and st['packsDamaged'] == 0, 'its own check: every pack there, one fetched back is the same')
code, text, st, calls = run(a, 'send'); check(code == 0 and calls['send'] == 0 and calls['part'] == 0 and names(a) == have, 'a second run sends nothing at all'); check(held(a)[:3] == before, 'what else lies there is as it was')
code, text, st, calls = run(a, 'check', '--fetch', 'all'); check(code == 0 and st['packsFetchedBack'] == total and calls['send'] == 0, f'check with all {total} packs fetched back: all the same')

# a pack damaged at Telegram's; one gone
row = [m for m in held(a) if m['content']['@type'] == 'messageDocument' and '.pack' in m['content']['caption']['text']][5]['content']; b = a / f"{row['document']['document']['id']}.bin"; d = b.read_bytes(); b.write_bytes(d[:500] + bytes([d[500] ^ 1]) + d[501:])
code, text, st, calls = run(a, 'check', '--fetch', 'all'); check(code == 4 and st['packsDamaged'] == 1, 'a damaged pack is found')
code, text, st, calls = run(a, 'send', '--fetch', 'all'); check(code == 0 and calls['send'] == 1 and names(a)[-1] == row['caption']['text'] and st['packsDamaged'] == 0, 'the next sending replaces that one pack and nothing else')
c = out / 'gone'; shutil.copytree(a, c); (c / 'messages.json').write_text(json.dumps([m for m in held(a) if (m['content'].get('caption') or {}).get('text') != packs[3]], ensure_ascii=False)); code, text, st, calls = run(c, 'check'); check(code == 4 and st['packsMissing'] == 1, 'a missing pack is found')
code, text, st, calls = run(c, 'send'); check(code == 0 and calls['send'] == 1, 'and sent')
code, text, st, calls = run(out / 'spoilt', 'send', '--fetch', 'all', faults={'send': {'2': 'spoil'}}); check(code == 0 and calls['send'] == total + 2 and 'DAMAGED' in text, 'a pack spoilt on its way there: found by the check and sent again in the same run')

# large packs go the other way (more than 10 MB); a file that changes while it is sent
code, text, st, calls = run(out / 'large', 'send', '--fetch', 'all', lst=packs_of(11 << 20, 'large.json')); check(code == 0 and st['packs'] < 7 and max(p['content']['document']['document']['size'] for p in held(out / 'large')) == 11 << 20 and calls['most'] == 3, f'packs over 10 MB: {st["packs"]}, three parts under way at once, all fetched back the same')

# through run_saltline.sh, as on the Mac (needs zsh and caffeinate; elsewhere left out)
if shutil.which('zsh') and shutil.which('caffeinate'):
    py = old / '.telegram-test-venv/bin/python'; py.parent.mkdir(parents=True); py.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n'); py.chmod(0o755); sha = '047c416d'; other = local / 'saltline-small/saltline047c416.stream'; stream.rename(other); (lane / 'STREAM_SHA').write_text(sha + '\n')
    d = json.loads(one.read_text()); d['level'] = 'saltline047c416'; own = cells / 'store'; own.mkdir()
    with gzip.open(own / 'saltline047c416.json.gz', 'wt') as g: g.write(json.dumps(d))
    def lane_run(words, faults):
        at = out / 'lane'; at.mkdir(exist_ok=True); (at / 'faults.json').write_text(json.dumps(faults)); (lane / 'TG_SEND').write_text(words); (at / 'calls.json').unlink(missing_ok=True)
        return subprocess.run([cells / 'run_saltline.sh', 'compile'], capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': str(HERE / 'standin'), 'STANDIN': str(at), 'SALTLINE_TEST_WAITS': '0.001'}), at
    r, at = lane_run('', {'part': {'9': 'stop ' + str(lane)}}); check(r.returncode == 3 and (lane / 'TG_SEND.part').exists() and not (lane / 'TG_SEND').exists(), 'run_saltline.sh, an empty TG_SEND, stopped: TG_SEND.part'); print(r.stdout[-300:] + r.stderr[-300:])
    r, at = lane_run('beside send --fetch 2\n', {}); t0 = time.time(); check(r.returncode == 0 and 'beside the lane' in r.stdout, 'TG_SEND with "beside": the lane is free at once')
    while time.time() - t0 < 60 and not (lane / 'TG_SEND.done').exists(): time.sleep(0.5)
    check((lane / 'TG_SEND.done').exists() and not (lane / 'TG_SEND.part').exists(), 'it goes on by itself to the end: TG_SEND.done')
    lists = sum('saltline047c416.store/list-' in json.dumps(m, ensure_ascii=False) for m in held(at)); check(json.loads((lane / 'tg-send.json').read_text())['packsFetchedBack'] == 2 and lists == 1, f'two packs fetched back as asked, {lists} list'); print((lane / 'tg-send.log').read_text()[-900:])
else: print('left out: run_saltline.sh (no zsh or caffeinate here)')
print('SENDER TEST OK' if not failed else f'SENDER TEST: {failed} FAILED'); sys.exit(1 if failed else 0)
