# mirror: reflections, mirrors, small scenery (25 December 2026)

Branch w25-mirror (from 22d48235), pushed to swift-try/mirror25. NOTHING of this has been seen on the phone. Pictures of it are from CPU copies of the phone's own shader lines and files.

## 1. The panoramas (reports25/mirror-envs/: e*.rze + envs.json, same names and format)
Wrong: not one van and one plane. The run of 24 December lacked ALIVE=0 (the kilometre's and the ring's runs have it): EVERY panorama had other cars in it (a white van passes close about every 72 m), people, goats, terns; the "plane" is one tern
two metres before the lens at e641400. Cure: the main session's new run 51708904332 with ALIVE=0; converted by playback/envs.py, unchanged.
All are there: 167 (the old set had 166: metre 6222 was missing, and is now there). Against the old pictures: away from what was taken out they differ by 0.7 of 255 on average (saving as JPG), so light and places are the same.
Before and after: reports25/mirror-panoramas-before-after.jpg.
I looked at the horizon band of all 167 (road both ways, sea side; the hill side of about half of them): no car, person, animal or bird before the lens; the panorama camera throws no shadow; no seam where left meets right.
On the phone: copy all e*.rze over those in STREAM/playback-car. envs.json too: it has one entry more (e622200); so the store's list of files must be made anew.

## 2. The mirrors (c9201a20, Real.swift rz_rear; off: -mirrors-plain)
Wrong: the two door mirrors' glass is set for the driver's eyes (it faces inward by 46 degrees, down by 6). Seen from the chase camera it threw the look sideways across the car, straight through the body: the glass showed a patch of asphalt or paint beside the car, never the road behind.
Now each place of the glass shows what it shows the man at the wheel: the road left behind, right way round for a mirror (sea on the left, hill on the right), about 23 degrees wide, a little domed, from the two panoramas of this place.
Proof: reports25/mirror-doors.jpg (rows: before; after; the true view back; the same mirrored). Drawn at four places 2 m apart between two panoramas: what is behind slides along the glass and does not jump; a thing within some 10 m of the car doubles a little half way between.
Smooth at 300 km/h: all 166 panoramas are in memory (status of the runs so far: held 166 of 166), two mixed every frame, none loaded while driving; that it runs smoothly is reckoned from this, not seen. The picture's softness follows the glass's size on the screen. It asks the panoramas once where the glass asked several times before, so it should not cost more; not measured.
INNER MIRROR: the car's model has none. I built one and took it out again: from behind the roof hides it, from in front its back covers the driver's visor, and no camera of the game ever sees its glass.
Left: the car's own flank is not seen in the mirrors' inner edge.

## 3. Specks and water's edge (f4d35e91, b3cf4cbf)
- Specks in the grass under the rail: the live sea put the MAP's colour (brighter shallows, white streaks) into every slit between blades, while the blades' own pixels carry the picture's darker water. Within about 150 m the water now keeps the pictures' own colour;
  waves, breakers and glitter run on it as before. Off: -sea-map-near. Ten pictures left out and drawn from the others, strip under the rail: mean error 38.7 -> 36.6 of 255 (6 better, 1 a little worse, 3 the same), speckle against the truth 1.31 -> 1.22 (1 = as calm as the true picture).
  Before and after: reports25/mirror-specks-before-after.jpg. So it is calmer, not gone: some speckle stays, and shallow water truly IS seen under the rail in the cloud's pictures.
- Water's edge pieces at speed (pf_edge_f) took the clouds' shadow piece by piece; now not at all, like the water's other pieces there (the live sheet lays it on once). Off: -sea-squares. Only written: no CPU copy of that drawing exists.
- Tried and dropped: moving the water in the slits to the grass's distance (calmer, but further from the truth in 4 of 5 pictures, by up to 12 %).

## 4. Wires and palms (sh_under_f; off: -no-under)
Films: at 200 km/h straight ahead (205006 film-1) wires are whole, single, without white. With the camera swung (042218, 225629) white slashes run through palm crowns beside every wire and pole.
Cause: a wire runs along the road as the camera does, so every picture has it before the same strip of a crown; nobody ever saw that strip, and the sky shone through. Now it is guessed from nine pixels beside, with a twentieth of the weight.
Pictures left out (9 views): in the pixels that change the mean error falls from 29.3 to 27.0 (8 of 9 better; compared softened by two pixels only 6 of 9). Swinging in steps of 0.4 degrees at metre 6066: change from step to step 5.61 -> 5.46, strongly changing pixels 1.22 -> 1.07 %. Drawn: reports25/mirror-wires-before-after.jpg.
Cost: up to 4 more samples where the nearer half of an edge square hides the further one (was: nothing drawn). GPU not measured.
The splinters at the water tower are the missing pictures (ring run 51707057103), not this.

## 5. Ring run 51707057103
RING_LINE

## Cloud check
CHECK_LINE

## Films that would prove it
- Mirrors: `-crawl 300 -film 6 -film-at -200:0:0` and parked `900:0:0`; look at both door mirrors. Same with -mirrors-plain.
- Specks, wires: parked at 878 and 660 of the pictures, swung slowly to the sea side (878:0:-100, 660:0:-60); then with -sea-map-near and with -no-under.
- Edge pieces: `-crawl 150 -film 6 -film-at -200:0:0` with clouds; then -sea-squares.
- GPU: VARIANTS parked and swung: plain, -no-under, -mirrors-plain.
