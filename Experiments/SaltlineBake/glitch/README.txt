Tools of 24 December 2026 for finding glitches (they read from /tmp/shadow: paths as used that day).
sim.cpp, drive.py   the phone's drawing of the cloud's pictures on the processor, without car and wind (g++ -O3 -march=native -o sim sim.cpp)
patch.py, pair.py   what jumps when the pair of pictures changes, along the whole kilometre; the two frames side by side
over.py             whatever hangs over the asphalt, found in the pictures' own depth
film_det.py         looks for jumps in a film the phone made of itself (-film)
weed_*.py           took the floating shrub at 456 to 460 m and its shadow out of 37 source pictures (branch saltline-km-51484730261-90): the road
                    behind it comes from the same road further on, the verge from the views beyond it, through their depth
