#!/usr/bin/env python3
"""Package only explicit probe sources; verify extracted integrity and unavailable-CUDA behavior."""
import argparse
import gzip
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import tempfile
import build_hallow_gamestream as core

ROOT=Path(__file__).resolve().parents[1]
FILES=["CloudGaming/computeProbe/ProbeRaster.h","CloudGaming/computeProbe/ComputeProbeCUDA.cu",
       "CloudGaming/computeProbe/ComputeControl.swift",
       "CloudGaming/computeProbe/ComputeProbeHost.swift","CloudGaming/computeProbe/probe_raster_cpu_control.cpp",
       "CloudGaming/computeProbe/README.md","CloudGaming/computeProbe/LICENSE.txt",
       "Scripts/run_hallow_cuda_probe.py","Scripts/test_hallow_compute_probe.py","Scripts/build_hallow_gamestream.py",
       "PCGameRuntime/Core/Streaming/HallowStreamProtocol.swift"]


def verify(folder,files):
    for name,digest in files.items():
        relative=PurePosixPath(name)
        path=folder/name
        if relative.is_absolute() or ".." in relative.parts or not path.resolve().is_relative_to(folder.resolve()):
            raise RuntimeError("Unsafe source path")
        if not path.is_file() or path.is_symlink() or core.sha(path)!=digest:
            raise RuntimeError("Source integrity mismatch: "+name)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--local-receipt",type=Path,required=True)
    a=p.parse_args()
    local=json.loads(a.local_receipt.read_text())
    if local.get("status")!="LOCAL_FUNCTIONAL_PASS" or local["hardwareDecode"]["hardwareDecodedFrames"]!=900:
        raise SystemExit("A complete30-second900frame local control is required")
    verify(ROOT,local["sourceSHA256"])
    for name,digest in local["artifactSHA256"].items():
        if core.sha(a.local_receipt.resolve().parent/name)!=digest: raise SystemExit("Local control artifact changed")
    output=a.output.resolve();output.mkdir(parents=True,exist_ok=False)
    files={name:core.sha(ROOT/name) for name in FILES}
    manifest={"version":1,"scope":"Original probe source only; not provider approval/attestation","files":files}
    manifest_bytes=(json.dumps(manifest,indent=2)+"\n").encode()
    archive=output/"hallow-compute-worker-probe.tar.gz"
    with archive.open("wb") as raw, gzip.GzipFile(filename="",mode="wb",mtime=0,fileobj=raw) as compressed, tarfile.open(fileobj=compressed,mode="w") as tar:
        for name in sorted([*files,"SOURCE-SHA256.json"]):
            data=manifest_bytes if name=="SOURCE-SHA256.json" else (ROOT/name).read_bytes()
            info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o644;info.mtime=0
            tar.addfile(info,io.BytesIO(data))
    with tempfile.TemporaryDirectory(prefix="hallow-compute-bundle-") as scratch:
        extracted=Path(scratch)
        with tarfile.open(archive,"r:gz") as tar:
            for member in tar.getmembers():
                if not member.isfile() or member.name not in [*files,"SOURCE-SHA256.json"]: raise RuntimeError("Unexpected archive member")
                path=extracted/member.name;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(tar.extractfile(member).read())
        verify(extracted,files)
        result=subprocess.run([sys.executable,str(extracted/"Scripts/run_hallow_cuda_probe.py"),"--preflight-only","--output",str(extracted/"preflight")],
                              cwd=extracted,capture_output=True,text=True,timeout=30)
        (output/"extracted-preflight.log").write_text(result.stdout+result.stderr)
        preflight=json.loads((extracted/"preflight/receipt.json").read_text())
        # This particular packaging control is intentionally executed on the no-CUDA Mac.
        if result.returncode!=2 or preflight["status"]!="NOT_RUN_CUDA_TOOLCHAIN_OR_GPU_UNAVAILABLE" or preflight["cpuRendererFallback"]:
            raise RuntimeError("Extracted no-CUDA negative control failed")
        corrupt=extracted/FILES[0];data=bytearray(corrupt.read_bytes());data[0]^=1;corrupt.write_bytes(data)
        try: verify(extracted,files)
        except RuntimeError: rejected=True
        else: raise RuntimeError("Corrupted source bundle was accepted")
    verify(ROOT,files)
    receipt={"status":"SOURCE_BUNDLE_VERIFIED_CUDA_NOT_RUN","sourceSHA256":files,"packageScriptSHA256":core.sha(Path(__file__)),
             "archiveSHA256":core.sha(archive),"archiveBytes":archive.stat().st_size,"archiveMembers":len(files)+1,
             "freshExtractionHashesMatch":True,"sourceCorruptionRejected":rejected,"extractedPreflightExitCode":result.returncode,
             "extractedPreflightStatus":preflight["status"],"cudaCompilationTested":False,"cudaExecution":False,
             "cocoonExecutionVerified":False,"phoneUsed":False,"gtaGameplay":False,
             "qualifiedLocalReceiptSHA256":core.sha(a.local_receipt.resolve())}
    (output/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps({"status":receipt["status"],"archive":str(archive),"archiveSHA256":receipt["archiveSHA256"]}))


if __name__=="__main__": main()
