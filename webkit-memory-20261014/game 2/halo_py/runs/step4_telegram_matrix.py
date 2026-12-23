"""STEP 4.1: halo_telegram_bench2.py at parallel 16/32 x chunk 8/4 MiB, 45 MiB per run, striped (pipelined 512-KiB GetFile)
download so 16/32 requests are really outstanding; upload concurrency is capped by the number of chunk documents.
Credentials: loaded from the local TelegramConfig.plist into the child environment only (user-approved 2026-10-25);
never printed or written. Saved Messages only; bench2 deletes its own messages in finally and verifies 0 leftovers."""
from datetime import datetime, timezone
import json, os, plistlib, signal, subprocess, sys, time
from pathlib import Path
GAME = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(GAME))
from phase1_network_baseline import interface_bytes

def main():
    os.umask(0o077); os.chdir(GAME)
    env = os.environ.copy()
    if not (env.get('TG_API_ID') and env.get('TG_API_HASH')):
        with Path('/Users/syedkhaja/game/Reports/local/TelegramConfig.plist').open('rb') as handle:
            values = plistlib.load(handle)
        env['TG_API_ID'], env['TG_API_HASH'] = str(values['api_id']), values['api_hash']
    python = str(GAME / '.telegram-test-venv/bin/python'); start = interface_bytes()
    out = GAME / 'halo_py/runs'; state = dict(state='running', runs=[], traffic_cap_bytes=450_000_000, started_utc=datetime.now(timezone.utc).isoformat())
    status = out / 'step4_telegram_status.json'
    def record():
        state['interface_bytes_all_en'] = interface_bytes() - start; status.write_text(json.dumps(state, indent=2) + '\n')
    matrix = [(int(c), int(p)) for c, p in (a.split('x') for a in sys.argv[1:])] or [(8, 16), (8, 32), (4, 16), (4, 32)]
    try:
        for i, (chunk, parallel) in enumerate(matrix):
            if i: print('waiting 30 s between runs', flush=True); time.sleep(30)
            name = f'step4_c{chunk}_p{parallel}_striped'; state['current'] = name; record(); print('start', name, flush=True)
            with (out / (name + '.log')).open('w') as log:
                child = subprocess.Popen([python, 'halo_telegram_bench2.py', '--mb', '45', '--chunk-mib', str(chunk),
                                          '--parallel', str(parallel), '--download-mode', 'striped'], env=env, stdout=log, stderr=subprocess.STDOUT)
                while child.poll() is None:
                    if interface_bytes() - start > state['traffic_cap_bytes']:
                        child.send_signal(signal.SIGINT); child.wait(); raise RuntimeError('traffic budget reached; stopped with cleanup')
                    time.sleep(0.5)
            if child.returncode: raise RuntimeError(name + ' failed; see its log')
            res = json.loads(Path('halo_telegram_results_v2.json').read_text())
            if not (res['sha256_match'] and res['cleanup_verified'] and res['leftover_test_messages'] == 0):
                raise RuntimeError(name + ' failed acceptance')
            Path('halo_telegram_results_v2.json').rename(out / (name + '.json')); state['runs'].append(name + '.json'); record()
            print(json.dumps(res), flush=True)
        state['state'] = 'success'
    except BaseException as error:
        state['state'] = 'failed'; state['error_type'] = type(error).__name__; state['error'] = str(error)[:200]; raise
    finally:
        state['finished_utc'] = datetime.now(timezone.utc).isoformat(); record()

if __name__ == '__main__':
    main()
