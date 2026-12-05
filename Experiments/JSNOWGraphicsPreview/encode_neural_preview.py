#!/usr/bin/env python3
"""Present actually computed neural frames, with source timing and clear labels."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0,str(Path(__file__).resolve().parent))
from make_preview import encoder


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--frames',type=Path,required=True)
    p.add_argument('--student',type=Path)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    meta=json.loads((a.frames/'receipt.json').read_text())
    a.output.mkdir(exist_ok=False)
    fontpath='/System/Library/Fonts/Supplemental/Arial.ttf'
    def font(n):return ImageFont.truetype(fontpath,n)
    def compose(images,labels):
        w,h=(640,360) if len(images)==3 else (800,450)
        total=len(images)*w+32*(len(images)+1)
        canvas=Image.new('RGB',(total,h+164),'#111720');d=ImageDraw.Draw(canvas)
        d.text((32,16),'HALLOW / GTA APPEARANCE EXPERIMENT',font=font(24),fill='#eef4fc')
        for i,(im,label) in enumerate(zip(images,labels)):
            x=32+i*(w+32)
            d.text((x,60),label,font=font(18),fill='#80e4bd' if i else '#b8c5d6')
            rgb=cv2.cvtColor(cv2.resize(im,(w,h),interpolation=cv2.INTER_LINEAR),cv2.COLOR_BGR2RGB)
            canvas.paste(Image.fromarray(rgb),(x,92))
        d.text((32,h+110),f'Offline CPU processing | {meta["fps"]:.3f} source frames/s | Same frames and timing',font=font(16),fill='#afbdcc')
        d.text((32,h+136),'Neural reference: REGEN, Pasios & Nikolaidis. Predicted appearance; live iPhone power/FPS unmeasured.',font=font(16),fill='#91a1b4')
        return cv2.cvtColor(np.asarray(canvas),cv2.COLOR_RGB2BGR)
    recipes=['neural','comparison']+(['student','three-way'] if a.student else [])
    records={}
    for recipe in recipes:
        def frame(n):
            x=cv2.imread(str(a.frames/f'{n:05}-input.png'))
            y=cv2.imread(str(a.frames/f'{n:05}-neural.png'))
            if x is None or y is None:raise RuntimeError('Missing computed frame')
            if recipe=='neural':return y
            if recipe=='comparison':return compose([x,y],['ORIGINAL GTA FRAME','REGEN NEURAL REFERENCE / CPU'])
            z=cv2.imread(str(a.student/f'{n:05}-student.png'))
            if z is None:raise RuntimeError('Missing computed student frame')
            if recipe=='student':return z
            return compose([x,y,z],['ORIGINAL GTA FRAME','REGEN NEURAL REFERENCE','TINY SPATIAL STUDENT / CPU'])
        first=frame(0);height,width=first.shape[:2]
        target=a.output/f'{recipe}.mp4'
        with (a.output/f'{recipe}-encode.log').open('wb') as log:
            proc,cmd=encoder(target,width,height,meta['fps'],log)
            try:
                for n in range(meta['frames']):
                    im=frame(n);proc.stdin.write(im.tobytes())
                    if n==meta['frames']//2:cv2.imwrite(str(a.output/f'{recipe}-middle.jpg'),im)
                proc.stdin.close()
                if proc.wait(timeout=180)!=0:raise RuntimeError('Encoder failed')
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        cap=cv2.VideoCapture(str(target));decoded=0
        while True:
            ok,im=cap.read()
            if not ok:break
            if im.shape[:2]!=(height,width):raise RuntimeError('Wrong decoded shape')
            decoded+=1
        rate=cap.get(cv2.CAP_PROP_FPS);cap.release()
        if decoded!=meta['frames'] or abs(rate-meta['fps'])>0.001:raise RuntimeError('Frame/timing verification failed')
        records[recipe]={'path':target.name,'frames':decoded,'fps':rate,
            'sha256':hashlib.file_digest(target.open('rb'),'sha256').hexdigest(),'bytes':target.stat().st_size,'command':cmd}
        print(json.dumps({'encoded':recipe,'frames':decoded}),flush=True)
    (a.output/'videos.json').write_text(json.dumps(records,indent=2)+'\n')


if __name__=='__main__':main()
