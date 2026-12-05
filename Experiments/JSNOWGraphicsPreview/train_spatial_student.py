#!/usr/bin/env python3
"""Single-clip teacher/student experiment; no universal or iPhone claim.

An original small depthwise CNN predicts a coarse appearance residual. Original
high-resolution pixels supply the fine detail. The teacher is REGEN; training
and chronological held-out frames must remain separately reported.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

import cv2
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F


class AppearanceStudent(nn.Module):
    def __init__(self):
        super().__init__()
        layers = [nn.Conv2d(3, 16, 3, padding=1), nn.ReLU()]
        for _ in range(4):
            layers += [nn.Conv2d(16, 16, 3, padding=1, groups=16), nn.ReLU(),
                       nn.Conv2d(16, 16, 1), nn.ReLU()]
        layers += [nn.Conv2d(16, 3, 1)]
        self.layers = nn.Sequential(*layers)
        nn.init.zeros_(self.layers[-1].weight)
        nn.init.zeros_(self.layers[-1].bias)

    def forward(self, x):
        return torch.tanh(self.layers(x)) * 0.75


def tensor(im, width=160, height=90):
    im = cv2.cvtColor(cv2.resize(im, (width, height), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
    return torch.from_numpy(np.ascontiguousarray(im.transpose(2, 0, 1)[None])).float()/127.5-1


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--frames',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--steps',type=int,default=1200)
    args = p.parse_args()
    if not 100 <= args.steps <= 4000: p.error('100..4000 training steps required')
    meta = json.loads((args.frames/'receipt.json').read_text())
    if meta['device'] != 'cpu' or meta['frames'] < 30: raise ValueError('Complete teacher sequence required')
    args.output.mkdir(exist_ok=False)
    torch.manual_seed(20261201)
    rng = np.random.default_rng(20261201)
    torch.set_num_threads(2); torch.set_num_interop_threads(1)
    cv2.setNumThreads(1); cv2.ocl.setUseOpenCL(False)
    model = AppearanceStudent().cpu()
    split = meta['frames']//2
    training = list(range(0,split,3))
    data = []
    for n in training:
        x=cv2.imread(str(args.frames/f'{n:05}-input.png'))
        y=cv2.imread(str(args.frames/f'{n:05}-neural.png'))
        data.append((tensor(x),tensor(y)))
    optim = torch.optim.Adam(model.parameters(),lr=0.003)
    history = []
    start=time.perf_counter()
    for step in range(args.steps):
        x,y=data[int(rng.integers(len(data)))]
        residual=model(x)
        prediction=torch.clamp(x+residual,-1,1)
        tv=(residual[:,:,1:,:]-residual[:,:,:-1,:]).abs().mean()+(residual[:,:,:,1:]-residual[:,:,:,:-1]).abs().mean()
        loss=F.l1_loss(prediction,y)+0.005*tv
        optim.zero_grad(set_to_none=True);loss.backward();optim.step()
        if step%100==0 or step==args.steps-1:
            record={'step':step,'loss':float(loss.detach()),'elapsed_seconds':time.perf_counter()-start}
            history.append(record);print(json.dumps(record),flush=True)
    model.eval()
    torch.save(model.state_dict(),args.output/'appearance-student.pth')
    times, metrics = [], []
    with torch.inference_mode():
        # Warm up the same path without video encoding or file IO in timing.
        for _ in range(8):model(data[0][0])
        for n in range(meta['frames']):
            image=cv2.imread(str(args.frames/f'{n:05}-input.png'))
            teacher=cv2.imread(str(args.frames/f'{n:05}-neural.png'))
            start=time.perf_counter_ns()
            residual=model(tensor(image))[0].numpy().transpose(1,2,0)
            residual=cv2.resize(residual,(image.shape[1],image.shape[0]),interpolation=cv2.INTER_LINEAR)
            rgb=cv2.cvtColor(image,cv2.COLOR_BGR2RGB).astype(np.float32)/127.5-1
            result=np.clip((rgb+residual+1)*127.5,0,255).astype(np.uint8)
            result=cv2.cvtColor(result,cv2.COLOR_RGB2BGR)
            times.append((time.perf_counter_ns()-start)/1e6)
            cv2.imwrite(str(args.output/f'{n:05}-student.png'),result)
            if n>=split:
                metrics.append({'frame':n,'input_to_teacher_mae':float(np.abs(image.astype(float)-teacher).mean()),
                    'student_to_teacher_mae':float(np.abs(result.astype(float)-teacher).mean())})
    report={
        'status':'SINGLE_CLIP_COARSE_SPATIAL_STUDENT_NOT_UNIVERSAL_GRAPHICS_UPGRADE',
        'parameters':sum(p.numel() for p in model.parameters()),'torch':torch.__version__,
        'device':'cpu','threads':2,'input_size':[160,90],
        'training_frames':training,'heldout_start_frame':split,'training_steps':args.steps,'history':history,
        'native_frame_rate':meta['fps'],'frames':meta['frames'],'cpu_processing_ms':times,
        'median_ms':float(np.median(times)),'p95_ms':float(np.percentile(times,95)),
        'heldout':metrics,'teacher_receipt_sha256':hashlib.file_digest((args.frames/'receipt.json').open('rb'),'sha256').hexdigest(),
        'iphone_tested':False,'phone_power_measured':False,'live_120fps_verified':False,
        'limitations':'Later frames of the same short clip only. Coarse neural residual, not recovered ground-truth material detail. No motion vectors, depth, recurrent state or verified game fidelity.',
    }
    (args.output/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['status','parameters','median_ms','p95_ms']}),flush=True)


if __name__=='__main__':main()
