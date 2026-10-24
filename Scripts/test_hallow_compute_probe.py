#!/usr/bin/env python3
"""Build and qualify original compute graphics on Mac; never claim provider execution."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import select
import struct
import subprocess
import time
import build_hallow_gamestream as core

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/"CloudGaming/computeProbe"
SOURCES=["CloudGaming/computeProbe/ProbeRaster.h","CloudGaming/computeProbe/ComputeProbeHost.swift",
         "CloudGaming/computeProbe/ComputeControl.swift",
         "CloudGaming/computeProbe/probe_raster_cpu_control.cpp","CloudGaming/computeProbe/ComputeProbeCUDA.cu",
         "PCGameRuntime/Core/Streaming/HallowStreamProtocol.swift","Scripts/test_hallow_compute_probe.py",
         "Scripts/run_hallow_cuda_probe.py","Scripts/build_hallow_gamestream.py"]


def reference(width,shift,reverse=False):
    """Independent flat-top triangle oracle via linear barycentric equations."""
    height=width*9//16; result=bytearray()
    for y in range(height):
        for x in range(width):
            value,depth=0xff080c18,0xffffffff
            for ident in ([1,0] if reverse else [0,1]):
                ax=(width//4+shift if ident else width//8)*2
                ay=(height//4 if ident else height//8)*2
                bx=(3*width//4+shift if ident else 7*width//8)*2
                cx=(width//2+(shift if ident else 0))*2
                cy=(3*height//4 if ident else 7*height//8)*2
                den=(bx-ax)*(cy-ay)
                b=(2*x+1-ax)*(cy-ay)-(2*y+1-ay)*(cx-ax)
                c=(2*y+1-ay)*(bx-ax)
                a=den-b-c; candidate=200 if ident else 600
                if min(a,b,c)>=0 and candidate<depth:
                    light=((b*8//den)^(c*8//den))&1
                    value=([0xff236e55,0xff46dcaa] if ident else [0xff6e232d,0xffdc4b5f])[light]
                    depth=candidate
            result.extend(struct.pack("<II",value,depth))
    return bytes(result)


def require_equal(actual,expected,name):
    if actual!=expected: raise RuntimeError(f"Independent pixel/depth oracle mismatch: {name}")


def validate_pixels(folder):
    checks=[]
    for shift in [-16,0,16]:
        previous=None
        for reverse in [False,True]:
            path=folder/f"pixels-{shift}-{int(reverse)}.raw"
            actual=path.read_bytes(); expected=reference(64,shift,reverse)
            require_equal(actual,expected,path.name)
            if previous is not None and actual!=previous: raise RuntimeError("Depth result depends on draw order")
            previous=actual
            checks.append({"file":path.name,"sha256":hashlib.sha256(actual).hexdigest(),"pixels":64*36})
    # Explicit semantic controls: background, front occlusion, both checker values.
    samples=list(struct.iter_unpack("<II",reference(64,0)))
    if samples[0]!=(0xff080c18,0xffffffff) or samples[18*64+32][1]!=200:
        raise RuntimeError("Oracle's known background/occlusion controls failed")
    if not {0xff236e55,0xff46dcaa}.issubset({v for v,d in samples}):
        raise RuntimeError("Oracle checker texture control failed")
    corrupted=bytearray(previous);corrupted[0]^=1
    try: require_equal(bytes(corrupted),reference(64,16,True),"deliberately corrupted negative control")
    except RuntimeError: pass
    else: raise RuntimeError("Corruption control failed")
    return {"cases":checks,"totalPixelDepthComparisons":6*64*36,"drawOrderInvariant":True,"knownOcclusionAndTextureControls":True,"singleByteCorruptionRejected":True}


def decoder_batches(frames):
    """Keep the existing decoder's30..240frame bound; each batch starts at IDR."""
    keyframes=[]
    for i,frame in enumerate(frames):
        data=base64.b64decode(frame["data"],validate=True);offset=0;idr=False
        while offset<len(data):
            if len(data)-offset<4: raise RuntimeError("AVCC prefix")
            size=int.from_bytes(data[offset:offset+4],"big");offset+=4
            if size<1 or size>len(data)-offset: raise RuntimeError("AVCC size")
            idr|=(data[offset]&31)==5;offset+=size
        if idr: keyframes.append(i)
    if not keyframes or keyframes[0]!=0: raise RuntimeError("Initial keyframe missing")
    start=0;batches=[]
    while start<len(frames):
        candidates=[i for i in [*keyframes,len(frames)] if 30<=i-start<=240 and (i==len(frames) or len(frames)-i>=30)]
        if not candidates: raise RuntimeError("Cannot split into bounded keyframe-aligned decoder batches")
        end=max(candidates);batches.append(frames[start:end]);start=end
    return batches


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--seconds",type=int,choices=range(1,31),default=30)
    p.add_argument("--width",type=int,choices=[640,1280],default=640)
    p.add_argument("--decoder-receipt",type=Path,default=ROOT/"Reports/local/hallow-worker-20261024/h264-adapter-v3/receipt.json")
    a=p.parse_args()
    processes=core.output(["ps","-Ao","comm"]).splitlines()
    if any(Path(x.strip()).name in {"xcodebuild","swift-frontend","clang","make","cmake","ld"} for x in processes): raise SystemExit("Build lane occupied")
    decoder_report=json.loads(a.decoder_receipt.read_text())
    decoder=a.decoder_receipt.resolve().parent/"hardware-decode-probe"
    if decoder_report.get("status")!="PASS" or core.sha(decoder)!=decoder_report["artifactSHA256"][decoder.name]:
        raise SystemExit("Existing hardware decoder binary is not sealed")
    inputs={name:core.sha(ROOT/name) for name in SOURCES}
    folder=a.output.resolve();folder.mkdir(parents=True,exist_ok=False)
    report={"date":"2026-10-24","status":"INCOMPLETE","sourceSHA256":inputs,"commands":[],"decoderSHA256":core.sha(decoder),
            "executionScope":"Intel development Mac only","cocoonExecution":False,"cudaExecution":False,"gtaGameplay":False,"phoneUsed":False}
    def run(command,log,timeout=180):
        report["commands"].append(command)
        with (folder/log).open("w") as f: subprocess.run(command,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,timeout=timeout,check=True)
    with (ROOT/"Reports/local/wine-pipeline.log").open("a") as f:
        f.write("\nHALLOW COMPUTE "+datetime.now(timezone.utc).isoformat()+" Sole sequential Swift threads2 + bounded actual Metal compute "+folder.name+"\n")
    try:
        sanitizer=folder/"cpu-raster-control"
        run(["xcrun","clang++","-std=c++17","-Wall","-Wextra","-Werror","-O1","-g",
             "-fsanitize=address,undefined","-fno-omit-frame-pointer",str(BASE/"probe_raster_cpu_control.cpp"),
             "-o",str(sanitizer)],"cpu-sanitizer-build.log")
        cpu_folder=folder/"cpu-control";cpu_folder.mkdir()
        for shift in [-16,0,16]:
            for reverse in [0,1]:
                command=[str(sanitizer),str(shift),str(reverse)];report["commands"].append(command)
                with (cpu_folder/f"pixels-{shift}-{reverse}.raw").open("wb") as output, (folder/"cpu-sanitizer-run.log").open("ab") as error:
                    subprocess.run(command,stdout=output,stderr=error,timeout=20,check=True)
        report["cpuSanitizerOracleControl"]=validate_pixels(cpu_folder)
        # Embed exact shared shader source so the worker has no runtime source-file dependency.
        source=(BASE/"ProbeRaster.h").read_text()
        if '#"""' in source or '"""#' in source: raise RuntimeError("Shader literal delimiter")
        generated=folder/"RasterSource.swift"
        generated.write_text('let hallowProbeRasterSource = #"""\n'+source+'\n"""#\n')
        binary=folder/"compute-probe-host"
        run(["xcrun","swiftc","-O","-parse-as-library","-num-threads","2",str(BASE/"ComputeProbeHost.swift"),str(BASE/"ComputeControl.swift"),
             str(ROOT/"PCGameRuntime/Core/Streaming/HallowStreamProtocol.swift"),str(generated),"-o",str(binary)],"build.log")
        command=[str(binary),str(a.width),str(a.seconds),str(folder/"run")];report["commands"].append(command)
        with (folder/"worker.stderr.log").open("w") as log:
            process=subprocess.Popen(command,cwd=ROOT,stdout=subprocess.PIPE,stderr=log,bufsize=0)
            try:
                frames=[];received_bytes=0;deadline=time.monotonic()+a.seconds+40
                def read_exact(size):
                    nonlocal received_bytes
                    data=bytearray()
                    while len(data)<size:
                        remaining=deadline-time.monotonic()
                        if remaining<=0: raise RuntimeError("Worker timed out")
                        if not select.select([process.stdout],[],[],min(.2,remaining))[0]: continue
                        part=os.read(process.stdout.fileno(),size-len(data))
                        if not part: break
                        data.extend(part);received_bytes+=len(part)
                        if received_bytes>64*1024*1024: raise RuntimeError("Framed fixture exceeds64MiB")
                    return bytes(data)
                ended=False
                while not ended:
                    prefix=read_exact(4)
                    if not prefix: break
                    if len(prefix)!=4: raise RuntimeError("Short packet prefix")
                    size=int.from_bytes(prefix,"big")
                    if not 0<size<=3_000_000: raise RuntimeError("Frame bound")
                    payload=read_exact(size)
                    if len(payload)!=size: raise RuntimeError("Short packet")
                    message=json.loads(payload)
                    if message["kind"]=="frame": frames.append(message)
                    elif message["kind"]=="bye": ended=True
                    else: raise RuntimeError("Unexpected worker packet")
                    if len(frames)>900: raise RuntimeError("Frame count bound")
                if process.wait(timeout=10)!=0: raise RuntimeError("Compute worker failed; inspect worker.stderr.log")
            finally:
                if process.poll() is None: process.kill();process.wait()
                process.stdout.close()
        host=json.loads((folder/"run/host.json").read_text());report["host"]=host
        if not host["hardwareEncoder"] or len(frames)!=a.seconds*30 or host["distinctSampledImages"]<3:
            raise RuntimeError("Actual frame/input/encoding controls failed")
        report["pixelOracle"]=validate_pixels(folder/"run")
        fixture=folder/"frames.json";fixture.write_text(json.dumps(frames))
        batches=[]
        for index,batch in enumerate(decoder_batches(frames)):
            batch_file=folder/f"decode-batch-{index}.json";batch_file.write_text(json.dumps(batch))
            result_file=f"hardware-decode-{index}.json"
            run([str(decoder),str(batch_file)],result_file,timeout=120)
            batches.append(json.loads((folder/result_file).read_text()))
        report["hardwareDecode"]={"batches":batches,"hardwareDecodedFrames":sum(x["hardwareDecodedFrames"] for x in batches),
            "decodeErrors":sum(x["decodeErrors"] for x in batches),"hardwareDecoderConfirmed":all(x["hardwareDecoderConfirmed"] for x in batches),
            "fixtureFrameBoundPreserved":240,"keyframeAligned":True}
        if report["hardwareDecode"]["hardwareDecodedFrames"]!=len(frames) or report["hardwareDecode"]["decodeErrors"]:
            raise RuntimeError("Decode verification failed")
        if any(core.sha(ROOT/n)!=h for n,h in inputs.items()): raise RuntimeError("Source changed during qualification")
        report["artifactSHA256"]={str(p.relative_to(folder)):core.sha(p) for p in [binary,generated,fixture,sanitizer,folder/"run/host.json",
            *sorted(folder.glob("hardware-decode-*.json")),*sorted(folder.glob("decode-batch-*.json"))]}
        report["localFrameServiceBudgetMet"]=host["frameServiceMs"]["p95"]<=1000/30
        report["status"]="LOCAL_FUNCTIONAL_PASS" if report["localFrameServiceBudgetMet"] else "LOCAL_FUNCTIONAL_PASS_PERFORMANCE_TARGET_NOT_MET"
        report["limitations"]=["Original two-triangle compute scene; no Direct3D or GTA", "Metal on Intel Mac, not CUDA or Cocoon", "Synthetic controls; no live phone/network test", "Hardware decode is a subsequent phase, not concurrent end-to-end streaming", "No provider identity/attestation, AAA, thermal endurance or five-hour qualification"]
    except Exception as error:
        report["status"]="FAILED";report["failure"]=str(error);raise
    finally: (folder/"receipt.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"status":report["status"],"frames":len(frames),"pixelDepthComparisons":report["pixelOracle"]["totalPixelDepthComparisons"],"serviceP95Ms":host["frameServiceMs"]["p95"],"receipt":str(folder/"receipt.json")}))


if __name__=="__main__": main()
