# Cut 8: the voice. The same made voice as cut 7; a second round of takes spoken with more life (v8). Per line the take that was heard right, sits in the
# voice's own pitch, moves most in pitch and does not drag; chosen from cand8.json (made by the listing run) and fixed here by name.  ->  pick8.json, pickf8.json
import json
TEMPO = 1.04          # every line is played this much faster (pitch kept)
C = json.load(open('/home/claude/w/voice/cand8.json'))
PICK = dict(l1='7-1', l2a='7-1', l2b='7-1', l2c='8-1', l2d='7-1', l3a='7-1', l3b='7-3', l3c='8-1', l4a='8-2', l4b='8-2', l5='8-1', l6='8-1', l7='7-2', l8='7-2', l9a='8-2', l9b='7-1', l9c='8-1', l9d='8-2',
            l10='8-2', l11a='8-2', l11b='7-2', l11c='8-1', l11d='7-2', l12='7-1', l13='7-1')
P = {}
for l, s in PICK.items():
    r = next(x for x in C[l] if x['set'] == s); P[l] = dict(file=r['file'], sec=round(r['sec'] / TEMPO, 3), take=s, heard=r['heard'], pitch=round(r['f0']))
    print('%-5s %s %5.2f s %3d Hz | %s' % (l, s, P[l]['sec'], P[l]['pitch'], r['heard']))
json.dump({l: p['sec'] for l, p in P.items()}, open('/home/claude/w/voice/pick8.json', 'w')); json.dump(dict(tempo=TEMPO, lines=P), open('/home/claude/w/voice/pickf8.json', 'w')); print('all', round(sum(p['sec'] for p in P.values()), 1), 's')
