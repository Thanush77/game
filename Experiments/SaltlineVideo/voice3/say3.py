# The Short's voice, third try (1 Jan): several open voices read the lines, a listening model scores every reading, and the scores choose.
# Nobody's voice is copied: Kokoro's own made voices (Apache 2.0), Chatterbox's own built-in voice (MIT), Orpheus's own named voices (Apache 2.0).
# say3.py kokoro OUT | cb OUT SEED | orph OUT | hear OUT (-> takes.json: what Whisper heard, word times, and UTMOS, a model's guess at how natural it sounds, 1 to 5)
import sys, json, os, numpy as np, soundfile as sf
mode, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
L = [['n1', "This is running on an iPhone."], ['n2', "But the picture isn't the interesting part. The interesting part is what you can't see."],
     ['n3', "It ran at around a hundred and twenty frames a second, while using less than a quarter of the phone's graphics power."],
     ['n4', "More than three quarters of it was never needed. It had room to spare."], ['n5', "And here's what I didn't expect."],
     ['n6', "After twenty minutes of running, the phone was cooler than when it started."],
     ['n7', "Even the game's files are designed to live in your own private cloud space, instead of filling up your phone."],
     ['n8', "So this isn't really about one game."], ['n9', "It's about gaming on a phone without worrying about heat, performance or storage."],
     ['n10', "If you game on your phone, this one is for you."], ['end', "The full video and the hand cam are both on my channel."]]          # 1 Jan, 17:40: Andrew: about 60 seconds; the voice, the tone and the lines of the 28-second one were wrong. Calm and sure now, a person telling it, no shouting.
if os.environ.get('OLDLINES'): L = []
def trim(x, sr):
    e = np.convolve(np.abs(x), np.ones(int(sr * .01)) / int(sr * .01), 'same'); k = np.where(e > .006)[0]
    return x[max(0, k[0] - int(.03 * sr)):k[-1] + int(.10 * sr)] if len(k) else x
def keep(name, i, x, sr): x = trim(np.asarray(x, np.float32).reshape(-1), sr); sf.write(os.path.join(out, f'{name}-{i}.flac'), x, sr); print('said', name, i, round(len(x) / sr, 2), flush=True)
if mode == 'kokoro':
    from kokoro import KPipeline
    VO = dict(michael=('a', {'am_michael': 1}), fenrir=('a', {'am_fenrir': 1}), puck=('a', {'am_puck': 1}), echo=('a', {'am_echo': 1}), eric=('a', {'am_eric': 1}), liam=('a', {'am_liam': 1}), onyx=('a', {'am_onyx': 1}), adam=('a', {'am_adam': 1}),
              george=('b', {'bm_george': 1}), fable=('b', {'bm_fable': 1}), daniel=('b', {'bm_daniel': 1}), lewis=('b', {'bm_lewis': 1}), mifen=('a', {'am_michael': .5, 'am_fenrir': .5}), mipuck=('a', {'am_michael': .5, 'am_puck': .5}), feonyx=('a', {'am_fenrir': .6, 'am_onyx': .4}), heart=('a', {'af_heart': 1}))
    P = {}
    for name, (c, w) in VO.items():
        try:
            p = P.get(c) or P.setdefault(c, KPipeline(lang_code=c)); v = sum(p.load_voice(n) * k for n, k in w.items())
            for tag, sp in (('', 1.0), ('s', .92)):
                for i, t in L: keep(f'kk_{name}{tag}', i, np.concatenate([np.asarray(r.audio) for r in p(t, voice=v, speed=sp)]), 24000)
        except Exception as e: print('voice failed', name, str(e)[:200])
elif mode == 'cb':
    import torch; from chatterbox.tts import ChatterboxTTS
    m = ChatterboxTTS.from_pretrained(device='cpu'); s = int(sys.argv[3])
    for tag, ex, cfg in (('n', .5, .5), ('m', .65, .45)):          # the usual calm reading, and one a little warmer (the excited ones were wrong)
        for i, t in L: torch.manual_seed(s * 137 + 11); keep(f'cb_def{tag}{s}', i, m.generate(t, exaggeration=ex, cfg_weight=cfg, temperature=.7).numpy(), m.sr)
elif mode == 'orph':
    from orpheus_cpp import OrpheusCpp
    o = OrpheusCpp(verbose=False, lang='en')
    for v in ([sys.argv[3]] if len(sys.argv) > 3 and sys.argv[3] != 'orph' else ['leo', 'dan', 'zac']):
        for k in (1, 2):          # three readings of every line: this voice says a line differently each time, so the best one is picked after
            for i, t in L:
                try: sr, x = o.tts(t, options={'voice_id': v}); x = np.asarray(x).reshape(-1); keep(f'or_{v}{k}', i, x.astype(np.float32) / (32768.0 if x.dtype.kind == 'i' else 1.0), sr)
                except Exception as e: print('orpheus failed', v, i, str(e)[:200])
else:
    import glob, time, torch, torchaudio
    from faster_whisper import WhisperModel
    w = WhisperModel('small.en', device='cpu', compute_type='int8'); T = []; tx = dict(L)
    um = None
    for k in range(4):          # the score model comes from GitHub, which sometimes says "too many requests": try again a few times
        try: um = torch.hub.load('tarepan/SpeechMOS:v1.2.0', 'utmos22_strong', trust_repo=True); break
        except Exception as e: print('no UTMOS yet:', str(e)[:200], flush=True); time.sleep(20)
    for f in sorted(glob.glob(os.path.join(out, '*.flac'))):
        b = os.path.basename(f)[:-5]; line = b.rsplit('-', 1)[1]; x, sr = sf.read(f, dtype='float32'); r = dict(voice=b.rsplit('-', 1)[0], line=line, text=tx.get(line, ''), file=b + '.flac', sec=round(len(x) / sr, 3))
        x = x.reshape(-1) if x.ndim == 1 else x.mean(1); y = torchaudio.functional.resample(torch.from_numpy(x), sr, 16000).numpy()          # read here, not by Whisper's own file reader (it failed beside Kokoro)
        sg = list(w.transcribe(y, beam_size=3, word_timestamps=True)[0]); r['heard'] = ' '.join(s.text.strip() for s in sg); r['words'] = [[q.word.strip(), round(float(q.start), 3), round(float(q.end), 3)] for s in sg for q in (s.words or [])]
        if um is not None:
            try:
                with torch.no_grad(): r['utmos'] = round(float(um(torch.from_numpy(x.reshape(-1)).unsqueeze(0), sr)), 3)
            except Exception as e: r['utmos'] = str(e)[:80]
        T.append(r); print(r['file'], r['sec'], r.get('utmos'), '|', r['heard'], flush=True)
    json.dump(T, open(os.path.join(out, 'takes.json'), 'w'), indent=0)
