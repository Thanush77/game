#!/usr/bin/env python3
"""CPU-only, recorded-video appearance experiment. Never a live game/FPS claim."""
import argparse
import hashlib
import json
import platform
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
FFMPEG = ROOT / 'Reports/local/halo-tools/bin/ffmpeg'
FFPROBE = ROOT / 'Reports/local/halo-tools/bin/ffprobe'


def digest(p):
    return hashlib.file_digest(p.open('rb'), 'sha256').hexdigest()


def clarity(frame):
    # Small bounded spatial detail boost. No motion synthesis, object invention,
    # future frames, trained model, depth estimate, or temporal accumulation.
    luma = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
    low = cv2.GaussianBlur(luma, (3, 3), 0.8)
    detail = luma - low
    # Avoid boosting flat-area compression noise; limit edge overshoot.
    gain = np.minimum(np.abs(detail) / 12, 1) * 0.28
    correction = np.clip(detail * gain, -4, 4)
    return np.clip(frame.astype(np.float32) + correction[:, :, None], 0, 255).round().astype(np.uint8)


def font(size):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', size)


def compose(before, after, index, fps):
    # Two equally sized, equally scaled views. Text sits outside the source.
    w, h = 864, 506
    out = Image.new('RGB', (1792, 690), '#10151d')
    d = ImageDraw.Draw(out)
    d.text((32, 19), 'HALLOW  /  APPEARANCE STUDY', font=font(24), fill='#edf2f8')
    d.text((32, 62), 'ORIGINAL', font=font(18), fill='#aeb8c7')
    d.text((912, 62), 'CODE PAINTER GRADE + BOUNDED CLARITY', font=font(18), fill='#71e0b2')
    for x, frame in [(32, before), (912, after)]:
        rgb = cv2.cvtColor(cv2.resize(frame, (w, h), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
        out.paste(Image.fromarray(rgb), (x, 96))
    d.text((32, 620), f'Xonotic gameplay recording  |  {fps:g} source frames/s  |  {index / fps:04.1f}s', font=font(17), fill='#b6c0cf')
    d.text((32, 649), 'Offline CPU preview. No generated frames. Live iPhone FPS and power not measured.', font=font(17), fill='#94a0b1')
    return cv2.cvtColor(np.asarray(out), cv2.COLOR_RGB2BGR)


def encoder(output, width, height, fps, log):
    cmd = [str(FFMPEG), '-hide_banner', '-nostdin', '-loglevel', 'warning', '-n',
           '-f', 'rawvideo', '-pixel_format', 'bgr24', '-video_size', f'{width}x{height}',
           '-framerate', str(fps), '-i', 'pipe:0', '-an', '-c:v', 'libx265',
           '-preset', 'ultrafast', '-crf', '19', '-x265-params', 'pools=2:frame-threads=1:log-level=error',
           '-pix_fmt', 'yuv420p', '-tag:v', 'hvc1', '-color_primaries', 'bt709',
           '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+faststart', str(output)]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log), cmd


def extract(args):
    output = args.output.resolve()
    output.mkdir(exist_ok=False)
    (output / 'input').mkdir()
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    c = cv2.VideoCapture(str(args.input))
    if not c.isOpened():
        raise RuntimeError('Cannot decode source video')
    fps = c.get(cv2.CAP_PROP_FPS)
    if fps <= 0 or fps > 240 or not 0 < args.seconds <= 30:
        raise ValueError('Unsupported source rate or preview duration')
    first = round(args.start * fps)
    count = round(args.seconds * fps)
    if first < 0 or first + count > c.get(cv2.CAP_PROP_FRAME_COUNT):
        raise ValueError('Preview extends outside the source')
    c.set(cv2.CAP_PROP_POS_FRAMES, first)
    for i in range(count):
        ok, frame = c.read()
        if not ok:
            raise RuntimeError(f'Source ended at frame {i}')
        if not cv2.imwrite(str(output / 'input' / f'{i:05}.png'), frame):
            raise RuntimeError('PNG write failed')
    c.release()
    (output / 'input.json').write_text(json.dumps({
        'path': str(args.input.resolve()), 'sha256': digest(args.input),
        'start_frame': first, 'fps': fps, 'frames': count,
        'width': frame.shape[1], 'height': frame.shape[0],
        'source_page': 'https://commons.wikimedia.org/wiki/File:Xonotic_0-8-2_gameplay.webm',
        'source_attribution': 'Drummyfish and Xonotic developers; GPL-3.0-or-later',
    }, indent=2) + '\n')
    print(json.dumps({'extracted': count, 'output': str(output)}), flush=True)


def render(args):
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    out = args.output.resolve()
    meta = json.loads((out / 'input.json').read_text())
    times, deltas, grade_deltas = [], [], []
    (out / 'enhanced-frames').mkdir()
    for i in range(meta['frames']):
        name = f'{i:05}.png'
        original = cv2.imread(str(out / 'input' / name))
        graded = cv2.imread(str(out / 'graded' / name))
        if original is None or graded is None or graded.shape != original.shape:
            raise RuntimeError(f'Missing or mismatched frame {i}')
        t = time.perf_counter_ns()
        enhanced = clarity(graded)
        times.append((time.perf_counter_ns() - t) / 1e6)
        deltas.append(float(np.mean(np.abs(enhanced.astype(float) - original))))
        grade_deltas.append(float(np.mean(np.abs(graded.astype(float) - original))))
        cv2.imwrite(str(out / 'enhanced-frames' / name), enhanced)
        if i in [0, meta['frames'] // 2, meta['frames'] - 1]:
            cv2.imwrite(str(out / f'comparison-{i:05}.jpg'), compose(original, enhanced, i, meta['fps']))
    if max(deltas) == 0 or min(grade_deltas) == 0:
        raise RuntimeError('Appearance processing produced no change')
    # Sequential encodes: no parallel encoder/build lane on this Mac.
    commands = []
    for kind in ['enhanced', 'comparison', 'original']:
        width, height = (1792, 690) if kind == 'comparison' else (meta['width'], meta['height'])
        target = out / f'{kind}.mp4'
        with (out / f'{kind}-encode.log').open('wb') as log:
            p, cmd = encoder(target, width, height, meta['fps'], log)
            try:
                for i in range(meta['frames']):
                    name = f'{i:05}.png'
                    frame = cv2.imread(str(out / ('input' if kind == 'original' else 'enhanced-frames') / name))
                    if kind == 'comparison':
                        original = cv2.imread(str(out / 'input' / name))
                        frame = compose(original, frame, i, meta['fps'])
                    p.stdin.write(frame.tobytes())
                p.stdin.close()
                if p.wait(timeout=180) != 0:
                    raise RuntimeError(f'{kind} encode failed')
            finally:
                if p.poll() is None:
                    p.kill(); p.wait()
            commands.append(cmd)
        probe = json.loads(subprocess.check_output([str(FFPROBE), '-v', 'error', '-count_frames',
            '-select_streams', 'v:0', '-show_entries', 'stream=width,height,avg_frame_rate,nb_read_frames,duration',
            '-of', 'json', str(target)]))
        stream = probe['streams'][0]
        if int(stream['nb_read_frames']) != meta['frames'] or (stream['width'], stream['height']) != (width, height):
            raise RuntimeError('Encoded video verification failed')
        (out / f'{kind}-probe.json').write_text(json.dumps(probe, indent=2) + '\n')
        print(json.dumps({'video': str(target), 'frames': stream['nb_read_frames']}), flush=True)
    cp = json.loads((out / 'code-painter-receipt.json').read_text())
    def stats(v):
        return {'median_ms': float(np.median(v)), 'p95_ms': float(np.percentile(v, 95))}
    report = {
        'status': 'RECORDED_GAMEPLAY_APPEARANCE_PREVIEW_ONLY',
        'platform': platform.platform(), 'input': meta,
        'upstream_commit': subprocess.check_output(['git', '-C', str(ROOT / 'ThirdParty/code-painter'), 'rev-parse', 'HEAD'], text=True).strip(),
        'cpu_clarity_ms': times, 'cpu_clarity_summary': stats(times),
        'browser_grade_summary': stats(cp['grade_and_forced_readback_ms']),
        'mean_absolute_rgb_delta_per_frame': deltas, 'encode_commands': commands,
        'processing_requested_gpu_acceleration': False,
        'iphone_gpu_power_measured': False, 'iphone_120fps_verified': False,
        'dlss_quality_equivalence_verified': False, 'frame_interpolation': False,
        'audio': 'Preview is silent; source retained untouched with its original audio',
        'artifacts': {x: {'sha256': digest(out / x), 'bytes': (out / x).stat().st_size}
                      for x in ['enhanced.mp4', 'comparison.mp4', 'original.mp4', 'colour-lut33.png']},
    }
    (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ['status', 'browser_grade_summary', 'cpu_clarity_summary']}), flush=True)


def validate_lut(args):
    out = args.output.resolve()
    meta = json.loads((out / 'input.json').read_text())
    lut = cv2.imread(str(out / 'colour-lut33.png'))
    if lut is None or lut.shape != (33, 1089, 3):
        raise ValueError('LUT shape is invalid')
    lut = lut[:, :, ::-1].reshape(33, 33, 33, 3).astype(float)
    nodes = np.round(np.arange(33) * 255 / 32)
    rng, errors = np.random.default_rng(90210), []
    for n in [0, meta['frames'] // 2, meta['frames'] - 1]:
        original = cv2.imread(str(out / 'input' / f'{n:05}.png'))[:, :, ::-1].reshape(-1, 3)
        graded = cv2.imread(str(out / 'graded' / f'{n:05}.png'))[:, :, ::-1].reshape(-1, 3)
        idx = rng.choice(len(original), 4096, replace=False)
        a, expected = original[idx].astype(float), graded[idx].astype(float)
        lo = np.clip(np.searchsorted(nodes, a, side='right') - 1, 0, 31)
        f = (a - nodes[lo]) / (nodes[lo + 1] - nodes[lo])
        actual = np.zeros_like(a)
        for r in [0, 1]:
            for g in [0, 1]:
                for b in [0, 1]:
                    w = ((f[:, 0] if r else 1 - f[:, 0]) *
                         (f[:, 1] if g else 1 - f[:, 1]) *
                         (f[:, 2] if b else 1 - f[:, 2]))
                    actual += w[:, None] * lut[lo[:, 1] + g, lo[:, 2] + b, lo[:, 0] + r]
        errors.extend(np.abs(np.round(actual) - expected).reshape(-1).tolist())
    report = {
        'scope': 'CPU trilinear 33-cube approximation against actual upstream grade on sampled source pixels from 3 frames',
        'samples': 12288, 'max_rgb_code_error': max(errors),
        'mean_rgb_code_error': float(np.mean(errors)), 'p99_rgb_code_error': float(np.percentile(errors, 99)),
        'runtime_cost_measured': False, 'iphone_tested': False, 'spatial_clarity_included': False,
    }
    if report['max_rgb_code_error'] > 2:
        raise RuntimeError('LUT approximation exceeds two RGB levels on the sample')
    (out / 'lut-validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('stage', choices=['extract', 'render', 'validate-lut'])
    p.add_argument('--input', type=Path)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--start', type=float, default=27)
    p.add_argument('--seconds', type=float, default=8)
    args = p.parse_args()
    if args.stage == 'extract':
        if args.input is None: p.error('--input required for extract')
        extract(args)
    elif args.stage == 'render':
        render(args)
    else:
        validate_lut(args)


if __name__ == '__main__':
    main()
