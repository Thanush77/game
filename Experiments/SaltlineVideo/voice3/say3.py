# The Short's voice, third try (1 Jan): several open voices read the lines, a listening model scores every reading, and the scores choose.
# Nobody's voice is copied: Kokoro's own made voices (Apache 2.0), Chatterbox's own built-in voice (MIT), Orpheus's own named voices (Apache 2.0).
# say3.py kokoro OUT | cb OUT SEED | orph OUT | hear OUT (-> takes.json: what Whisper heard, word times, and UTMOS, a model's guess at how natural it sounds, 1 to 5)
import sys, json, os, numpy as np, soundfile as sf
mode, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
L = [['c1', "What if I told you that you could play a game like this on any iOS or Android devices, with no bigger system, no expensive hardware, no rented GPUs, and no cloud streaming?"],
     ['c1a', "What if I told you that you could play a game like this on any iOS or Android devices,"], ['c1b', "with no bigger system, no expensive hardware, no rented GPUs, and no cloud streaming?"],
     ['c2', "And that it runs fully locally on your mobile devices, smoothly, without heating up, even after hours of play?"],
     ['c3', "Sounds fake, right? So what if I told you that it's real?"],
     ['c3a', "Sounds fake, right?"], ['c3b', "So what if I told you that it's real?"], ['c9a', "And you no longer have to worry about storage."], ['c9b', "Why?"],          # the same locked words, read as separate sentences so a real pause can stand between them
     ['c4', "This is me, playing the actual game, running fully locally on an iPhone, as you can see."], ['c5', "It has already been tested and measured."],
     ['c6', "It is built entirely for mobile."], ['c7', "And what if I told you that it gets even better?"],
     ['c8', "You get groundbreaking graphics, the kind that make you stop and stare."],
     ['c9', "And you no longer have to worry about storage. Why?"],
     ['c10', "Because we designed the game's files to live in your own private cloud space, instead of filling up your phone."],
     ['c11', "We made this to remove the biggest problems that mobile players face."],
     ['c12', "It is for everyone who ever wished their phone could play games like this."], ['c13', "And this is only the beginning."],
     ['c14', "The full video and the hand cam are both waiting for you on my channel."],
     ['d1', "I always wanted to play games like this. But I never could."],
     ['d2', "These games demanded bigger, more powerful machines than I could ever own, and on a phone they meant heat, waiting, and storage that was always full."],
     ['d3', "And now, what if I told you that you could play a game like this on any iOS or Android devices, with no bigger system, no rented GPUs, no hardware running somewhere else, and no cloud streaming, fully locally?"],
     ['d3a', "And now, what if I told you that you could play a game like this on any iOS or Android devices,"], ['d3b', "with no bigger system, no rented GPUs, no hardware running somewhere else, and no cloud streaming, fully locally?"],
     ['d4', "You do not have to take my word for it."],
     ['d5', "What you are watching is a real hand-cam recording of the game, running entirely on an iPhone."],
     ['d6', "Nothing is hidden, nothing is assisting it, and every result has been tested and measured."],
     ['d7', "And it does not merely run. It runs beautifully."],
     ['d8', "The picture is rich in detail, the motion is smooth, and it is built so efficiently that the phone is never pushed to its limit, even after hours of play."],
     ['d9', "Even storage, the oldest worry in mobile gaming, is taken care of."],
     ['d10', "The game's files are designed to rest in a private cloud space, leaving the phone's own storage for everything else."],
     ['d11', "For years, big machines, heat and storage stood between players like me and the games we dreamed of."],
     ['d12', "We built this to clear the way, for every mobile player."], ['d13', "And there is much more to see."],
     ['d14', "The full video and the hand cam are on my channel."]]          # 2 Jan, 12:27: Andrew said start. c = Short 1 (after a 4-second gameplay opening), d = Short 2 (the same facts told as a player's story). Both scripts were shaped line by line with him on a call and locked.
if os.environ.get('OLDLINES'): L = []
_lf = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'LINES'); _only = set(open(_lf).read().split()) if os.path.exists(_lf) else set(); L = [x for x in L if not _only or x[0] in _only]          # file LINES: read only these lines (empty or missing: all)
def trim(x, sr):
    e = np.convolve(np.abs(x), np.ones(int(sr * .01)) / int(sr * .01), 'same'); k = np.where(e > .006)[0]
    return x[max(0, k[0] - int(.03 * sr)):k[-1] + int(.10 * sr)] if len(k) else x
def keep(name, i, x, sr): x = trim(np.asarray(x, np.float32).reshape(-1), sr); sf.write(os.path.join(out, f'{name}-{i}.flac'), x, sr); print('said', name, i, round(len(x) / sr, 2), flush=True)
if mode == 'kokoro':
    from kokoro import KPipeline
    VO = dict(michael=('a', {'am_michael': 1}), fenrir=('a', {'am_fenrir': 1}), puck=('a', {'am_puck': 1}), echo=('a', {'am_echo': 1}), eric=('a', {'am_eric': 1}), liam=('a', {'am_liam': 1}), onyx=('a', {'am_onyx': 1}), adam=('a', {'am_adam': 1}),
              george=('b', {'bm_george': 1}), fable=('b', {'bm_fable': 1}), daniel=('b', {'bm_daniel': 1}), lewis=('b', {'bm_lewis': 1}), mifen=('a', {'am_michael': .5, 'am_fenrir': .5}), mipuck=('a', {'am_michael': .5, 'am_puck': .5}), feonyx=('a', {'am_fenrir': .6, 'am_onyx': .4}), heart=('a', {'af_heart': 1}))
    VO.update(lionyx=('a', {'am_liam': .7, 'am_onyx': .3}), lionyxb=('a', {'am_liam': .7, 'am_onyx': .3}), lionyx2=('a', {'am_liam': .55, 'am_onyx': .45}), limich=('a', {'am_liam': .5, 'am_michael': .5})); ONLY = sys.argv[3] if len(sys.argv) > 3 else ''; VO = {ONLY: VO[ONLY]} if ONLY in VO else VO          # one voice per job: a job that read every voice took too long
    P = {}
    for name, (c, w) in VO.items():
        try:
            p = P.get(c) or P.setdefault(c, KPipeline(lang_code=c)); v = sum(p.load_voice(n) * k for n, k in w.items())
            for tag, sp in (('', 1.0), ('f', 1.08), ('g', 1.15)):
                for i, t in L: keep(f'kk_{name}{tag}', i, np.concatenate([np.asarray(r.audio) for r in p(t, voice=v, speed=sp)]), 24000)
        except Exception as e: print('voice failed', name, str(e)[:200])
elif mode == 'cb':
    import torch; from chatterbox.tts import ChatterboxTTS
    m = ChatterboxTTS.from_pretrained(device='cpu'); s = int(sys.argv[3])
    for tag, ex, cfg in (('n', .5, .5), ('e', .72, .4)):          # the usual reading, and a livelier one (2 Jan: Andrew wants a bold, confident voice that sounds excited where the words are)
        for i, t in L: torch.manual_seed(s * 137 + 11); keep(f'cb_def{tag}{s}', i, m.generate(t, exaggeration=ex, cfg_weight=cfg, temperature=.7).numpy(), m.sr)
elif mode == 'orph':
    from orpheus_cpp import OrpheusCpp
    o = OrpheusCpp(verbose=False, lang='en')
    A3 = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != 'orph' else ''          # "zac.3" = the voice zac, reading number 3 (one reading per job, so several run side by side)
    for v in ([A3.split('.')[0]] if A3 else ['leo', 'dan', 'zac']):
        for k in ((int(A3.split('.')[1]),) if '.' in A3 else (1, 2)):          # three readings of every line: this voice says a line differently each time, so the best one is picked after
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
