# Cut 9 (31 December 2026)

Andrew on cut 8 (10:45): game clips were still everywhere. Show the game only at the start, where the voice says this game is running on an iPhone, and
nowhere else in the film. Remove the clip of the car from the front. The sound effects were bad. The music was so loud he could not hear the words.

## What changed
- The game is seen only in the first 20.5 s: the opening question (five clips: t2, t7, t9, q1, q6; none from the front), the phone (Y0), and "every frame of
  gameplay" (t1, side). After 20.5 s there is no picture of the game at all. Screens inside the 3D scenes only glow (glowscreen in explain.py).
- Y1 (results): no walls playing the game; a low blue light far behind. Y2 (storage): from 11.3 s the phone's glass fills with light. Y4 (far world): the
  phone's glass glows; first one road of light runs out from the phone ("just one road", 2.27 s), then the streets, mountains, machines; then the phone from
  behind (its back mirrors a soft light), then from the front. Y6 is new, for "a different approach ... this level of detail ... far less from the device":
  the hot chip goes calm under a ring of light, and a small world of fine lines opens over the phone.
- Sound: the voice and the music only. Every made sound effect is gone. The music lies 16 to 22 dB under the voice and rises only where nobody speaks
  (3.5 to 6.1 s, 41.7 to 43.8 s, and after the last line). mix9.py prints how far the voice stands above the music in the band of speech: 17 dB or more.
- The script, the voice takes and the timing on the music are as in cut 8.

## Files
full9.py, mix9.py, check8.py (reads full8 times; use the cut-9 copy), parts in trailer/c9; voice pick8.py.

## Not known
I cannot hear. Sound is judged by numbers only.

## State, 31 December 14:03
Whole and sent: /mnt/user-data/outputs/video/HALLOW full film.mp4, 105.0 s, 1920x1080, 60 frames a second, 6300 frames, decodes clean, -14.0 LUFS, peak -1.8 dB.
Checked: a picture from every second and both sides of every join (check9.py): the game is in the first 20.5 s only. No neighbouring 3D frames jump.
Render notes: free runners differ by a factor of two or three in speed; slow jobs were run a second time in small pieces (fin9h, fin9i) and the slow runs
cancelled (the join job still pushes what finished). Frames already inside finished parts were deleted here to make room; they are on the explain-fin* branches.
