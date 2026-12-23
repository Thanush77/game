"""Small synthetic encoded clips for decoder checks, never GTA gameplay."""
import base64,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from halo_stream.codec import LowLatencyEncoder
from halo_stream.scene import DrivingScene
def main(destination):
    scene=DrivingScene(320,192,seed=3);clips=[]
    for codec,name in [('libx264','h264'),('libx265','hevc')]:
        encoder=LowLatencyEncoder(320,192,60,2_000_000,codec=codec);packets=[]
        for i in range(12):
            if i==3:encoder.force_keyframe()
            encoded=encoder.encode(scene.render(i))
            if len(encoded)!=1:raise RuntimeError('Fixture encoder buffered a frame')
            packets.append(base64.b64encode(encoded[0][0]).decode())
        clips.append({'codec':name,'frames':packets});encoder.close()
    Path(destination).write_text(json.dumps({'clips':clips},separators=(',',':'))+'\n')
    print(json.dumps({'scope':'synthetic 320x192 codec fixture','codecs':[v['codec'] for v in clips],'framesPerCodec':12}))
if __name__=='__main__':main(sys.argv[1])
