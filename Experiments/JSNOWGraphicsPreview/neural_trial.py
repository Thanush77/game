#!/usr/bin/env python3
"""Local CPU photorealism-model trial; never a live-game/iPhone result.

Uses REGEN's reviewed, unmodified generator definition and author-supplied
GTA-to-Cityscapes weights. Do not substitute authors' enhanced video as input.
"""
import argparse
import functools
import hashlib
import importlib.util
import json
import math
import platform
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def model_for(weights):
    path = ROOT / 'ThirdParty/REGEN/onnx_utils/generator.py'
    spec = importlib.util.spec_from_file_location('regen_definition', path)
    definitions = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(definitions)
    model = definitions.GlobalGenerator(3, 3, ngf=64, n_downsampling=4, n_blocks=9,
        norm_layer=functools.partial(torch.nn.InstanceNorm2d, affine=False))
    state = torch.load(weights, map_location='cpu', weights_only=True)
    if isinstance(state, dict) and 'state_dict' in state:
        state = state['state_dict']
    model.load_state_dict(state, strict=True)
    del state
    model.to(device='cpu', dtype=torch.float32).eval()
    if any(p.device.type != 'cpu' for p in model.parameters()):
        raise RuntimeError('Non-CPU model rejected')
    return model


def infer(model, bgr, width):
    # Match RGB [-1,1] preprocessing. Reflect-pad to the model's required
    # multiple of 32, rather than stretching scene geometry to a new aspect.
    height = round(bgr.shape[0] * width / bgr.shape[1])
    original = cv2.resize(bgr, (width, height), interpolation=cv2.INTER_AREA)
    ph, pw = math.ceil(height / 32) * 32, math.ceil(width / 32) * 32
    top, left = (ph - height) // 2, (pw - width) // 2
    padded = cv2.copyMakeBorder(original, top, ph-height-top, left, pw-width-left, cv2.BORDER_REFLECT_101)
    rgb = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB).astype(np.float32) / 127.5 - 1
    tensor = torch.from_numpy(np.ascontiguousarray(rgb.transpose(2, 0, 1)[None]))
    start = time.perf_counter()
    with torch.inference_mode():
        result = model(tensor)
    milliseconds = (time.perf_counter() - start) * 1000
    if result.device.type != 'cpu' or not bool(torch.isfinite(result).all()):
        raise RuntimeError('Invalid inference result')
    rgb = np.clip((result[0].numpy().transpose(1, 2, 0) + 1) * 127.5, 0, 255).astype(np.uint8)
    bgr = cv2.cvtColor(rgb[top:top+height, left:left+width], cv2.COLOR_RGB2BGR)
    return original, bgr, milliseconds


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--weights', type=Path, required=True)
    parser.add_argument('--image', type=Path)
    parser.add_argument('--video', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--start-frame', type=int, default=120)
    parser.add_argument('--frames', type=int, default=1)
    parser.add_argument('--width', type=int, default=640)
    args = parser.parse_args()
    if bool(args.image) == bool(args.video) or not 1 <= args.frames <= 300 or not 128 <= args.width <= 1280:
        parser.error('One input required, 1..300 frames, width 128..1280')
    args.output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    started = time.perf_counter()
    model = model_for(args.weights)
    print(json.dumps({'loaded_seconds': time.perf_counter()-started,
        'parameters': sum(p.numel() for p in model.parameters()), 'device': 'cpu'}), flush=True)
    times, deltas, entries = [], [], []
    cap = None
    if args.video:
        cap = cv2.VideoCapture(str(args.video))
        if not cap.isOpened() or not cap.set(cv2.CAP_PROP_POS_FRAMES, args.start_frame):
            raise RuntimeError('Source video open/seek failed')
        fps = cap.get(cv2.CAP_PROP_FPS)
        count = args.frames
    else:
        count, fps = 1, 0
    for i in range(count):
        ok, frame = cap.read() if cap is not None else (True, cv2.imread(str(args.image)))
        if not ok or frame is None:
            raise RuntimeError('Missing input frame')
        original, generated, ms = infer(model, frame, args.width)
        times.append(ms)
        delta = float(np.abs(original.astype(float)-generated).mean())
        deltas.append(delta)
        for name, picture in [('input', original), ('neural', generated)]:
            target = args.output / f'{i:05}-{name}.png'
            cv2.imwrite(str(target), picture)
            entries.append({'path': target.name, 'sha256': sha(target)})
        if i == 0 or (i+1) % 15 == 0:
            cv2.imwrite(str(args.output / 'latest-comparison.jpg'), np.concatenate([original,generated],axis=1))
            print(json.dumps({'completed':i+1,'total':count,'inference_ms':ms,'mean_rgb_change':delta}),flush=True)
    if cap: cap.release()
    report = {
        'status': 'OFFLINE_NEURAL_APPEARANCE_TRIAL_ONLY', 'platform': platform.platform(),
        'torch': torch.__version__, 'device': 'cpu', 'threads': 2,
        'model': 'REGEN GTA-to-Cityscapes, author pretrained generator',
        'repo_commit':subprocess.check_output(['git','-C',str(ROOT/'ThirdParty/REGEN'),'rev-parse','HEAD'],text=True).strip(),
        'weights_sha256':sha(args.weights), 'weights_bytes':args.weights.stat().st_size,
        'generator_sha256':sha(ROOT/'ThirdParty/REGEN/onnx_utils/generator.py'),
        'input_sha256':sha(args.video or args.image), 'input_path':str(args.video or args.image),
        'input_start_frame':args.start_frame if args.video else None,
        'frames':count,'fps':fps,'width':original.shape[1],'height':original.shape[0],
        'inference_ms':times, 'mean_rgb_change':deltas,'files':entries,
        'iphone_tested':False,'real_time_120fps':False,'zero_gpu_power_measured':False,
        'new_details_are_predictions_not_verified_game_truth':True,
    }
    (args.output/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'finished':True,'median_ms':float(np.median(times))}),flush=True)


if __name__ == '__main__':
    main()
