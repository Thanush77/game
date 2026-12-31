# The film's second voice: a deep narrator that is nobody's. An open voice (Kokoro, Apache 2.0, its own made voices) speaks a short text; Chatterbox (MIT)
# takes its sound from that text and speaks the film's lines with more life. No real person's voice is copied.
# say2.py ref OUT REF        (Kokoro's room)      -> OUT/ref.wav, and every line in Kokoro's own reading (kk-REF-line.flac)
# say2.py clone OUT REF SEED (Chatterbox's room)  -> cb-REF-SEED-line.flac
# (31 Dec: Andrew found the reading flat. Seeds 1, 2 speak with more life (.72), seeds 3, 4 with much more (.9).)
# (31 Dec, later: the six Shorts. lines.json now holds their lines, tag vs1; the film's lines are in lines-film.json. Seeds 3, 4 at .82: .9 added stray words.)
# say2.py hear OUT REF SEED                       -> takes.json: what Whisper heard, and how natural a listening model finds each take
import sys, json, os, numpy as np, soundfile as sf
mode, out, ref = sys.argv[1:4]; os.makedirs(out, exist_ok=True); L = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lines.json')))['lines']
if os.environ.get('CHUNK'): ci, cn = (int(v) for v in os.environ['CHUNK'].split('/')); L = L[ci::cn]          # the Shorts have many lines: each job speaks every cn-th one
V = {'mo': ('a', {'am_michael': .55, 'am_onyx': .45}, .90), 'ge': ('b', {'bm_george': 1.0}, .92), 'fe': ('a', {'am_fenrir': .6, 'am_onyx': .4}, .90)}
REFTEXT = 'For years, better graphics meant bigger machines. So we asked a different question. What if the device already in your pocket, was enough? This is the story of how we found out.'
def trim(x, sr):
    e = np.convolve(np.abs(x), np.ones(int(sr * .01)) / int(sr * .01), 'same'); k = np.where(e > .006)[0]
    return x[max(0, k[0] - int(.03 * sr)):k[-1] + int(.10 * sr)] if len(k) else x
def keep(name, i, x, sr): x = trim(np.asarray(x, np.float32).reshape(-1), sr); sf.write(os.path.join(out, f'{name}-{i}.flac'), x, sr)
if mode == 'ref':
    from kokoro import KPipeline
    c, w, sp = V[ref]; p = KPipeline(lang_code=c); v = sum(p.load_voice(n) * k for n, k in w.items())
    say = lambda t, s: np.concatenate([np.asarray(r.audio) for r in p(t, voice=v, speed=s)])
    sf.write(os.path.join(out, 'ref.wav'), say(REFTEXT, sp), 24000)
    for i, t in L: keep(f'kk-{ref}', i, say(t, sp), 24000)
elif mode == 'clone':
    import torch; from chatterbox.tts import ChatterboxTTS
    m = ChatterboxTTS.from_pretrained(device='cpu'); s = int(sys.argv[4]); R = os.path.join(out, 'ref.wav')
    for i, t in L: torch.manual_seed(s * 137 + 11); keep(f'cb-{ref}-{s}', i, m.generate(t, audio_prompt_path=R, exaggeration=(.72 if s < 3 else .82), cfg_weight=(.3 if s < 3 else .28), temperature=.7).numpy(), m.sr)
else:
    import glob, subprocess
    from faster_whisper import WhisperModel
    w = WhisperModel('small.en', device='cpu', compute_type='int8'); T = []; tx = dict(L)
    try:
        from speechmos import dnsmos
    except Exception as e: dnsmos = None; print('no listening model:', e)
    for f in sorted(glob.glob(os.path.join(out, '*.flac'))):
        b = os.path.basename(f)[:-5]; line = b.rsplit('-', 1)[1]; x, sr = sf.read(f); r = dict(voice=b.rsplit('-', 1)[0], line=line, text=tx[line], file=b + '.flac', sec=round(len(x) / sr, 3))
        sg = list(w.transcribe(f, beam_size=3, word_timestamps=True)[0]); r['heard'] = ' '.join(s.text.strip() for s in sg); r['words'] = [[x.word.strip(), round(float(x.start), 3), round(float(x.end), 3)] for s in sg for x in (s.words or [])]          # when each word is said: the Shorts' captions follow the voice word by word
        if dnsmos:
            try:
                y = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-f', 'f32le', '-ac', '1', '-ar', '16000', '-'], capture_output=True).stdout, np.float32); y = y / max(1e-6, np.abs(y).max()) * .9
                if len(y) < 16000 * 2: y = np.concatenate([y, np.zeros(16000 * 2 - len(y), np.float32)])
                q = dnsmos.run(y, sr=16000); r['mos'] = {k: round(float(v), 3) for k, v in q.items() if isinstance(v, (int, float, np.floating))}
            except Exception as e: r['mos'] = str(e)[:80]
        T.append(r); print(r['file'], r['sec'], r.get('mos'), '|', r['heard'])
    json.dump(T, open(os.path.join(out, 'takes.json'), 'w'), indent=0)
