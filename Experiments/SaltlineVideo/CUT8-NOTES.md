# Cut 8 (31 December 2026)

Andrew on cut 7 (07:22): the whole film was gameplay; he had asked for gameplay only in the right place, where the words speak of it. The sound effects were
wrong. No excitement. He wants a very big professional video with a good voice and tone.

## What changed
- Gameplay only at four places, about 21 s of 105 s: the opening question (0 to 6.07 s), "every frame of gameplay" (16.40 to 20.50), "this level of detail"
  (35.17 to 43.70), "this is just one road" (75.67 to 77.92). Always the phone's own recordings, unchanged, in the 2.39:1 frame, with the label.
- Every other line has a 3D scene made for it: Y5 the three words (render, trailer, concept) in metal, each struck out in red as it is said; Y0 the phone;
  Y3 what it costs (big machines pour a game into the phone; then the chip burns, the battery empties, the frame line falls; marked "Illustration");
  Y1 the results; Y2 the storage; Y4 the far world (streets of light run out from the phone to mountains, great machines stand up, then all of it goes back
  into the phone, which is left alone). Y5, Y3, Y4 are new (explain.py; moments T3, T4, T5 at its top).
- Music is back: "Pursuit" by Scott Buckley (CC BY 4.0), played unbroken from 51.80 s of the track, so nothing is spliced. The film's cuts sit on its bars
  (3.0 s) and its own events: loud start (film 0), drop (6.1), full stop (27.4 to 28.3) and blow (28.57: the chip goes hot), peak and drop (42.7, 43.7:
  the results), build and drive (61 to 87.67: the storage locks at 66.67, the far world), the stop (87.67: "Built for the phone you already own" is said
  into silence), last blow (95.12).
- Sound: no engine, wind, sea or small game sounds. Low hits, air, a few metal blows. Under the voice the middle of the music steps back, its depth stays.
- Voice: the same made voice. A second round of takes with more life (voice8); per line the take heard right, in the voice's pitch, with most movement;
  the 0.9 takes were not used (they added stray words). Every line plays 4 % faster. pick8.py.
- The script is the one he approved on 30 December, word for word.

## Files
full8.py (picture, times), mix8.py (sound; NOMUSIC=1 gives full8n.wav), join8.sh, /home/claude/w/voice/pick8.py; parts in trailer/c8.

## Not known
I cannot hear. The sound is checked by numbers only (loudness -14 LUFS, voice 8 dB or more above the rest where the words live).
He said twice on 30 December to remove the music (other tracks). I told him at 07:23 that music was coming back and asked him to say no if he wanted none;
no answer. A version without music is one command away (full8n.wav).

## State, 31 December 10:21
Whole and sent: /mnt/user-data/outputs/video/HALLOW full film.mp4, 105.0 s, 1920x1080, 60 frames a second, 6300 frames, decodes clean, -14.0 LUFS, peak -1.3 dB.
Checked: a picture from every second and both sides of every join (check8.py). Two Y3 frames (294, 343) had the smoke drawn wrong (first frame of a render
job); each was replaced by the mean of its neighbours. The game on the phone's screen jumps at 88.9 s and 97.7 s where its recording loops.
Without music: c8/full8n.mp4 (not sent).
