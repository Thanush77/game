#!/usr/bin/env python3
"""Export the measured small student; CPU-only Mac numerical validation.

The iPhone loader must explicitly choose CPU_ONLY or CPU_AND_NE. Compute-unit
policy is a runtime option; saving a model does not persist a GPU prohibition.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

import cv2
import coremltools as ct
import numpy as np
import torch

from train_spatial_student import AppearanceStudent, tensor


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--student',required=True,type=Path)
    p.add_argument('--frames',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    a.output.mkdir(exist_ok=False)
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    cv2.setNumThreads(1);cv2.ocl.setUseOpenCL(False)
    model=AppearanceStudent().cpu().eval()
    weights=a.student/'appearance-student.pth'
    model.load_state_dict(torch.load(weights,map_location='cpu',weights_only=True),strict=True)
    sample=tensor(cv2.imread(str(a.frames/'00000-input.png')))
    traced=torch.jit.trace(model,sample)
    converted=ct.convert(traced,source='pytorch',convert_to='mlprogram',
        inputs=[ct.TensorType(name='image',shape=sample.shape,dtype=np.float32)],
        outputs=[ct.TensorType(name='appearance_residual',dtype=np.float32)],
        compute_precision=ct.precision.FLOAT16,minimum_deployment_target=ct.target.iOS17,
        compute_units=ct.ComputeUnit.CPU_ONLY)
    converted.short_description='Experimental single-clip coarse appearance student; not a game runtime or DLSS-equivalence result.'
    converted.author='HALLOW experiment; distilled from the REGEN author-pretrained GTA-to-Cityscapes model'
    converted.save(str(a.output/'AppearanceStudent.mlpackage'))
    meta=json.loads((a.frames/'receipt.json').read_text())
    errors=[];times=[]
    for n in [0,meta['frames']//2,meta['frames']-1]:
        x=tensor(cv2.imread(str(a.frames/f'{n:05}-input.png')))
        with torch.inference_mode():expected=model(x).numpy()
        for _ in range(4):converted.predict({'image':x.numpy()})
        for _ in range(12):
            start=time.perf_counter_ns();actual=converted.predict({'image':x.numpy()})['appearance_residual']
            times.append((time.perf_counter_ns()-start)/1e6)
        error=float(np.abs(actual-expected).max());errors.append(error)
        if not np.isfinite(actual).all() or error>0.005:raise RuntimeError('Converted model numerical mismatch')
    report={
        'status':'COREML_EXPORT_AND_MAC_CPU_PREDICTION_CHECK_ONLY',
        'coremltools':ct.__version__,'compute_units':'CPU_ONLY',
        'max_absolute_output_error':errors,'cpu_prediction_ms':times,
        'median_prediction_ms':float(np.median(times)),'p95_prediction_ms':float(np.percentile(times,95)),
        'scope':'Core ML prediction only; resizing, blend, game rendering, upload/display and copies excluded',
        'weights_sha256':hashlib.file_digest(weights.open('rb'),'sha256').hexdigest(),
        'iphone_tested':False,'neural_engine_tested':False,'phone_gpu_power_measured':False,
        'phone_runtime_policy_required':'Set MLModelConfiguration.computeUnits = .cpuAndNeuralEngine or .cpuOnly every time the model is loaded. Default .all permits GPU.',
    }
    (a.output/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['status','median_prediction_ms','p95_prediction_ms','max_absolute_output_error']}),flush=True)


if __name__=='__main__':main()
