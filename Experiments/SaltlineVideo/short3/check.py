# Looks at the finished file itself: size, rate, length, loudness, and frames pulled from it at the moments the words change.
import sys, json, subprocess, numpy as np, cv2, os
F = sys.argv[1]; HERE = '/home/claude/w/shorts3'
pr = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', F], capture_output=True, text=True).stdout)
for s in pr['streams']: print(s['codec_type'], s.get('codec_name'), s.get('width'), s.get('height'), s.get('r_frame_rate'), s.get('sample_rate'), s.get('nb_frames'), s.get('pix_fmt'))
print('length', pr['format']['duration'], 's, size', round(int(pr['format']['size']) / 1e6, 1), 'MB')
e = subprocess.run(['ffmpeg', '-v', 'error', '-i', F, '-f', 'null', '-'], capture_output=True, text=True).stderr; print('decode errors:', e.strip()[:200] or 'none')
l = subprocess.run(['ffmpeg', '-v', 'info', '-i', F, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr; print([x.strip() for x in l.split('\n') if 'I:' in x or 'Peak:' in x or 'LRA:' in x][-3:])
ts = [float(x) for x in sys.argv[2:]]; ims = []
for t in ts:
    b = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', F, '-frames:v', '1', '-f', 'image2pipe', '-vcodec', 'png', '-'], capture_output=True).stdout; ims.append(cv2.resize(cv2.imdecode(np.frombuffer(b, np.uint8), 1), (432, 768), interpolation=cv2.INTER_AREA))
if ims:
    rows = [np.hstack(ims[i:i + 6] + [np.zeros_like(ims[0])] * (6 - len(ims[i:i + 6]))) for i in range(0, len(ims), 6)]; cv2.imwrite(HERE + '/tmp/check.jpg', np.vstack(rows), [1, 88])
