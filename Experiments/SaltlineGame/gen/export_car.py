import sys, json, base64, numpy as np
sys.path.insert(0,'/Users/syedkhaja/game/Experiments/SaltlineGame/gen')
from car import car_parts
p = car_parts(); out = {}
for k,(V,F,N,UV) in p.items():
    # car: x fwd, y left, z up -> three: x right... we keep: X=-y (right), Y=z, Z=-x?  keep raw, convert in JS
    out[k] = {'v': base64.b64encode(V.astype(np.float32).tobytes()).decode(), 'f': base64.b64encode(F.astype(np.uint32).tobytes()).decode()}
    print(k, V.shape, F.shape)
json.dump(out, open('/Users/syedkhaja/game/Experiments/SaltlineGame/game/car.json','w'))

