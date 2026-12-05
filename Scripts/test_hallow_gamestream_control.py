#!/usr/bin/env python3
"""Seal/build/test native GameStream pairing and launch control components."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shlex
import subprocess
import build_hallow_gamestream as core

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/"CloudGaming/gameStream"
FILES=["HallowPairCrypto.h","HallowPairCrypto.c","HallowGameStreamControl.swift","HallowGameStreamHTTP.swift","control_probe.swift","test_pair_crypto.py"]


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--output",type=Path,required=True); a=p.parse_args()
    processes=core.output(["ps","-Ao","comm"]).splitlines()
    if any(Path(x.strip()).name in {"xcodebuild","swift-frontend","swift-driver","swiftc","clang","cmake","make","ld"} for x in processes):
        raise SystemExit("Build lane occupied")
    inputs={str(path.relative_to(ROOT)):core.sha(path) for path in [*[FOLDER/n for n in FILES],Path(__file__).resolve(),ROOT/"Scripts/build_hallow_gamestream.py"]}
    output=a.output.resolve(); output.mkdir(parents=True,exist_ok=False)
    report={"date":datetime.now(timezone.utc).isoformat(),"status":"INCOMPLETE","sourceSHA256":inputs,"commands":[],"liveSunshine":False,"phoneUsed":False,"telegramGPUExecution":False,"gtaGameplay":False}
    with (ROOT/"Reports/local/wine-pipeline.log").open("a") as f:f.write("\nHALLOW CONTROL "+datetime.now(timezone.utc).isoformat()+" Sole lane sequential native C/Swift threads2 "+output.name+"\n")
    def run(command,name,timeout=240):
        report["commands"].append(command)
        with (output/name).open("w") as log:subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=timeout)
    try:
        crypto_flags=shlex.split(core.output(["pkg-config","--cflags","--libs","libcrypto"]))
        common=["xcrun","clang","-std=c11","-O2","-Wall","-Wextra","-Werror","-I",str(FOLDER),str(FOLDER/"HallowPairCrypto.c")]
        run([*common,*crypto_flags,"-dynamiclib","-o",str(output/"pair-crypto.dylib")],"crypto-build.log")
        run([str(ROOT/".venv/bin/python"),str(FOLDER/"test_pair_crypto.py"),str(output/"pair-crypto.dylib")],"crypto-tests.log")
        include=shlex.split(core.output(["pkg-config","--cflags","libcrypto"]))
        run([*common,*include,"-c","-o",str(output/"pair-crypto.o")],"crypto-object.log")
        swift=["xcrun","swiftc","-O","-parse-as-library","-num-threads","2","-import-objc-header",str(FOLDER/"HallowPairCrypto.h"),
               *[str(FOLDER/n) for n in FILES if n.endswith(".swift")]]
        libraries=shlex.split(core.output(["pkg-config","--libs","libcrypto"]))
        run([*swift,str(output/"pair-crypto.o"),*libraries,"-o",str(output/"control-probe")],"swift-build.log")
        run([str(output/"control-probe")],"control-probe.json",timeout=120)
        report["protocolFixture"]=json.loads((output/"control-probe.json").read_text())
        sdk=core.output(["xcrun","--sdk","iphoneos","--show-sdk-path"]); openssl=ROOT/"ThirdParty/build/openssl-ios-install"
        report["iosOpenSSLArchiveSHA256"]=core.sha(openssl/"lib/libcrypto.a")
        run([*common,"-target","arm64-apple-ios17.0","-isysroot",sdk,"-I",str(openssl/"include"),"-c","-o",str(output/"pair-crypto-ios.o")],"ios-crypto.log")
        run([*swift,"-sdk",sdk,"-target","arm64-apple-ios17.0","-Xcc","-isysroot","-Xcc",sdk,
             "-Xclang-linker","-isysroot","-Xclang-linker",sdk,str(output/"pair-crypto-ios.o"),str(openssl/"lib/libcrypto.a"),"-o",str(output/"control-probe-ios")],"ios-swift-build.log")
        report["iosLinkedPlatform"]=core.output(["xcrun","vtool","-show-build",str(output/"control-probe-ios")])
        sdk_version=core.output(["xcrun","--sdk","iphoneos","--show-sdk-version"])
        if "platform IOS\n" not in report["iosLinkedPlatform"] or f"sdk {sdk_version}\n" not in report["iosLinkedPlatform"]:
            raise RuntimeError("Wrong iOS target or linker SDK")
        if any(core.sha(ROOT/n)!=digest for n,digest in inputs.items()): raise RuntimeError("Sources changed during qualification")
        report["artifactSHA256"]={p.name:core.sha(p) for p in [output/"pair-crypto.dylib",output/"control-probe",output/"control-probe-ios"]}
        report["independentCryptoTests"]=5
        report["limitations"]=["In-process GameStream protocol fixture, not a live Sunshine host", "Real URLSession transport compiled; positive mutual TLS, phone Keychain and real-host interoperability not yet qualified", "No game CPU/GPU provider, GTA, thermal/battery or five-hour test"]
        report["status"]="PASS"
    finally:(output/"receipt.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"status":report["status"],"protocolFixture":report["protocolFixture"],"receipt":str(output/"receipt.json")}))


if __name__=="__main__": main()
