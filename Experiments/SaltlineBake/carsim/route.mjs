// The 1 km route (5400-6400 m) as the game drives it: the middle of the right-hand lane, a point about every metre.
// node carsim/route.mjs > carsim/route.json
import path from 'path'; import { fileURLToPath } from 'url';
const here = path.dirname(fileURLToPath(import.meta.url));
const W = await import(path.join(here, '../../SaltlineGame/game/world.js'));
const road = W.buildRoad(); const out = [];
for (let i = 5400; i <= 6400; i++) { const lx = -road.ty[i], ly = road.tx[i]; out.push([+(road.x[i] - lx * 1.8).toFixed(3), +(road.y[i] - ly * 1.8).toFixed(3), +Math.atan2(road.ty[i], road.tx[i]).toFixed(5)]); }
console.log(JSON.stringify(out));
