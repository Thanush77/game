#!/usr/bin/env python3
"""Local NVIDIA-worker probe. Does not allocate servers, change CC mode or contact providers."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys
import build_hallow_gamestream as core
from test_hallow_compute_probe import validate_pixels

ROOT=Path(__file__).resolve().parents[1]
FILES=["CloudGaming/computeProbe/ProbeRaster.h","CloudGaming/computeProbe/ComputeProbeCUDA.cu",
       "Scripts/run_hallow_cuda_probe.py","Scripts/test_hallow_compute_probe.py","Scripts/build_hallow_gamestream.py"]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--width",type=int,choices=[640,1280],default=640)
    p.add_argument("--seconds",type=int,choices=range(1,31),default=30)
    p.add_argument("--preflight-only",action="store_true")
    p.add_argument("--encode",choices=["none","nvenc","cpu"],default="none")
    p.add_argument("--allocation-reference",default="",help="Optional non-secret operator allocation label; not verified by this probe")
    a=p.parse_args()
    output=a.output.resolve();output.mkdir(parents=True,exist_ok=False)
    before={name:core.sha(ROOT/name) for name in FILES}
    report={"status":"INCOMPLETE","atUTC":datetime.now(timezone.utc).isoformat(),"sourceSHA256":before,"commands":[],
            "allocationReferenceUnverified":a.allocation_reference,"providerIdentityVerified":False,"ccModeVerified":False,
            "cocoonExecutionVerified":False,"gtaGameplay":False,"phoneUsed":False,"cpuRendererFallback":False,
            "note":"This script runs on the current machine only; no remote access or provider registration is performed."}
    code=1
    def run(command,name,timeout=240):
        report["commands"].append(command)
        with (output/name).open("w") as log: subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=timeout)
    try:
        paths={name:shutil.which(name) for name in ["nvcc","nvidia-smi","ffmpeg","ffprobe"]}
        report["toolPaths"]=paths
        if not paths["nvcc"] or not paths["nvidia-smi"]:
            report["status"]="NOT_RUN_CUDA_TOOLCHAIN_OR_GPU_UNAVAILABLE";code=2
        else:
            run([paths["nvidia-smi"],"--query-gpu=name,driver_version","--format=csv,noheader"],"gpu-identity-unverified.txt",timeout=15)
            if a.preflight_only:
                report["status"]="PREFLIGHT_ONLY_NO_GPU_EXECUTION";code=0
            else:
                processes=core.output(["ps","-Ao","comm"]).splitlines()
                if any(Path(x.strip()).name in {"xcodebuild","swift-frontend","clang","make","cmake","nvcc","ld"} for x in processes):
                    raise RuntimeError("Build lane occupied")
                if a.encode!="none" and (not paths["ffmpeg"] or not paths["ffprobe"]):
                    raise RuntimeError("Requested encoding requires ffmpeg and ffprobe; no automatic downgrade")
                run([paths["nvcc"],"-std=c++17","-O2","--threads","2","-arch=native",str(ROOT/FILES[1]),"-o",str(output/"cuda-probe")],"cuda-build.log")
                command=[str(output/"cuda-probe"),str(a.width),str(a.seconds*30),str(output/"run")]
                if a.encode!="none": command.append("--emit-bgra")
                report["commands"].append(command)
                encoder=None;producer=None
                with (output/"cuda-run.log").open("w") as error, (output/"ffmpeg.log").open("w") as encoder_error:
                    try:
                        if a.encode!="none":
                            encoding=[paths["ffmpeg"],"-hide_banner","-loglevel","error","-f","rawvideo","-pixel_format","bgra",
                                      "-video_size",f"{a.width}x{a.width*9//16}","-framerate","30","-i","pipe:0","-an"]
                            if a.encode=="nvenc": encoding += ["-c:v","h264_nvenc","-preset","p1","-tune","ull"]
                            else: encoding += ["-c:v","libx264","-threads","2","-preset","ultrafast","-tune","zerolatency"]
                            encoding += ["-pix_fmt","yuv420p","-bf","0","-g","30","-b:v","2M",str(output/"video.mkv")]
                            report["commands"].append(encoding)
                            encoder=subprocess.Popen(encoding,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=encoder_error)
                        producer=subprocess.Popen(command,stdout=encoder.stdin if encoder else subprocess.DEVNULL,stderr=error)
                        if encoder: encoder.stdin.close()
                        if producer.wait(timeout=a.seconds+45): raise RuntimeError("CUDA producer failed")
                        if encoder and encoder.wait(timeout=30): raise RuntimeError("Requested video encoder failed; no fallback attempted")
                    finally:
                        for child in [producer,encoder]:
                            if child and child.poll() is None: child.kill();child.wait()
                report["cuda"]=json.loads((output/"run/cuda.json").read_text())
                if report["cuda"]["frames"]!=a.seconds*30: raise RuntimeError("CUDA frame count mismatch")
                report["pixelOracle"]=validate_pixels(output/"run")
                report["status"]="CUDA_GRAPHICS_ONLY_PASS_ENCODING_NOT_TESTED"
                if a.encode!="none":
                    run([paths["ffprobe"],"-v","error","-select_streams","v:0","-count_frames","-show_entries",
                         "stream=width,height,nb_read_frames,codec_name","-of","json",str(output/"video.mkv")],"decoded-video.json",timeout=60)
                    streams=json.loads((output/"decoded-video.json").read_text())["streams"]
                    if len(streams)!=1: raise RuntimeError("Unexpected stream count")
                    stream=streams[0]
                    if (int(stream["nb_read_frames"]),stream["width"],stream["height"],stream["codec_name"])!=(a.seconds*30,a.width,a.width*9//16,"h264"):
                        raise RuntimeError("Encoded/decoded video validation failed")
                    report["video"]=stream;report["encoderRequested"]=a.encode
                    report["status"]="CUDA_GRAPHICS_AND_WORKER_ENCODE_FUNCTIONAL_PASS"
                    report["mediaLimits"]="ffprobe counts decoded frames on worker; no phone hardware decode, image-quality or live-stream latency qualification"
                report["artifactSHA256"]={str(f.relative_to(output)):core.sha(f) for f in output.rglob("*") if f.is_file() and f.name!="receipt.json"}
                code=0
        if any(core.sha(ROOT/n)!=h for n,h in before.items()): raise RuntimeError("Inputs changed during probe")
    except Exception as error:
        report["status"]="FAILED";report["failure"]=str(error);code=1
    finally:
        (output/"receipt.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"status":report["status"],"receipt":str(output/"receipt.json"),"cocoonExecutionVerified":False}))
    return code


if __name__=="__main__": sys.exit(main())
