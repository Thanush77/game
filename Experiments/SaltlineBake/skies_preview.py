# SALTLINE: a look at candidate skies before one is built into a level. Each is a Poly Haven pure-sky photograph (CC0); this
# downloads the 2k file, lays its band round the horizon out flat with the sun in the middle, and writes one strip a sky.
# python3 skies_preview.py OUT sky_id [sky_id ...]
import json, os, sys, urllib.request
import numpy as np, cv2
UA = {'User-Agent': 'saltline-bake/1.0'}
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
for sky in sys.argv[2:]:
    try:
        f = json.load(urllib.request.urlopen(urllib.request.Request('https://api.polyhaven.com/files/' + sky, headers=UA), timeout=60))
        url = f['hdri']['2k']['hdr']['url']; p = os.path.join(out, sky + '.hdr')
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r, open(p, 'wb') as o: o.write(r.read())
        im = cv2.imread(p, cv2.IMREAD_UNCHANGED).astype(np.float32); H, W = im.shape[:2]
        lum = im.sum(-1); lum[: H // 4] = 0; lum[H * 6 // 10:] = 0; yb, xb = np.unravel_index(np.argmax(lum), lum.shape)
        im = np.roll(im, W // 2 - xb, axis=1)                               # the sun in the middle
        band = im[int(H * 0.2):int(H * 0.56)]                               # from 54 degrees up to 11 below the horizon
        key = float(np.exp(np.mean(np.log(band.sum(-1) / 3 + 1e-4))))
        rows = []
        for ex in (0.18, 0.4):                                              # two exposures: the clouds' shapes, then their bright edges held
            x = band * (ex / key); x = x * (2.51 * x + 0.03) / (x * (2.43 * x + 0.59) + 0.14)
            rows.append((np.clip(x, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8))
        sheet = np.vstack(rows); cv2.putText(sheet, '%s   sun %.1f deg up   peak %.0f' % (sky, (0.5 - yb / H) * 180, float(im.max())), (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        cv2.imwrite(os.path.join(out, sky + '.jpg'), sheet, [cv2.IMWRITE_JPEG_QUALITY, 86]); os.remove(p); print('SKY', sky, 'ok', flush=True)
    except Exception as ex:
        print('SKY', sky, 'FAILED', ex, flush=True)
