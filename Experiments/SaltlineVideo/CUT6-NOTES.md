# HALLOW film, cut 6 (30 December, 19:28 to 20:25). The pictures of cut 5 stay; words, voice and music are new.

Andrew, 19:28 to 19:36: "everything is good, but I have a problem with just the dialogues". Remove "How? That's our secret" (calling it a secret invites people to
expose it). Say that the game gives smooth 120 fps with modern AAA-level graphics; that SALTLINE is a AAA-graphics game; that the next games have AAA,
breathtaking graphics too (as coming). Change the music and the voice (a professional male voice). "Even the HALLOW introduction was not good ... it's like
advertising an app. It's the idea we are advertising. That idea is made into an app." The main advantages: no worry about storage, no worry about the processor
or hardware for AAA-level games. Dialogues more powerful and professional, not as if told to small children. Do not use his words as the dialogue.

## What was made
Order: hook (X9, X10) > the problem (X1, X2) > THE IDEA (X3: do the heavy work before you press play) > "We built that idea into an app. We call it HALLOW" (X7)
> the app (X14) > card "Two limits, removed: your processor, your storage" > 1 processor: no extra hardware (X13), measured share of the chip (X5), 120 fps and
heat (X6) > 2 storage (X4, future tense, "coming") > SALTLINE (X11, four cinema shots, 3 s real gameplay) > next (X12, coming) > ask > Part 2 card.
Every 3D scene at its own speed (no stretching). Script: voice2/lines.json; the lines used and their seconds: VO in full6.py.
Voice: Chatterbox speaking with the sound of a made Kokoro voice (am_michael + am_onyx; nobody's voice), run "SALTLINE voice 2", branches voice2-<ref>-<seed>;
chosen: cb-mo (deepest, about 111 Hz; all lines heard right by Whisper); no change of pitch in the mix. The listening model (DNSMOS) did not run: no ffmpeg on
the runner. Two more voices ready: cb-fe (lighter American), cb-ge (British). pick6.py chooses; a sample of the three: outputs/video/HALLOW voice options.mp3.
A real famous person's voice is not copied.
Music: Nightfall (Scott Buckley, CC BY 4.0): beats 0.75 s, bars 3 s from 10.35; film second = piece second - 54.60: its quiet part begins as the name lights up
(27.75), its bass comes in with the cinema (75.75); at 96.75 it jumps 32 bars on to its last bar; it lets go as the end card opens (99.75), its own quiet opening
lies under the end card. Other pieces fetched (branch video-music): emergent, resonance, red, simulacra, neon, pursuit, escape-velocity, electric-dreams,
icarus-2019, ascension, helios.
Result: outputs/video/HALLOW full film.mp4 = trailer/full6.mp4, 108.5 s, 1920x1080, 60 a second; -14.1 LUFS, true peak -1.3 dBTP. Checked by pictures taken
from the finished file every second; the sound only by its numbers and by what Whisper heard of each line, not by ear.
Careful: a push that touches Experiments/SaltlineVideo/voice2/ starts the voice-2 run; one that touches voice/ starts the old voice run.
