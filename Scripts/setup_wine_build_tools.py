#!/usr/bin/env python3
"""Build a pinned project-local Bison; no system package installation."""
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "3.8.2"
SHA256 = "9bba0214ccf7f1079c5d59210045227bcf619519840ebfa80cd3849cff5a5bf2"
URL = "https://ftp.gnu.org/gnu/bison/bison-3.8.2.tar.xz"


def main():
    archive = ROOT / f"ThirdParty/downloads/bison-{VERSION}.tar.xz"
    source = archive.parent / f"bison-{VERSION}"
    prefix = ROOT / "ThirdParty/build/bison"
    binary = prefix / "bin/bison"
    if not archive.exists():
        archive.parent.mkdir(parents=True,exist_ok=True)
        temporary = archive.with_suffix(".part")
        subprocess.run(["curl","-fLsS","--max-time","300",URL,"-o",str(temporary)],check=True,timeout=310)
        if hashlib.sha256(temporary.read_bytes()).hexdigest() != SHA256:
            raise RuntimeError("Bison archive checksum mismatch")
        temporary.rename(archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        raise RuntimeError("Bison archive checksum mismatch")
    if not source.exists():
        with tarfile.open(archive) as reader:
            reader.extractall(archive.parent,filter="data")
    log = ROOT / "Reports/local/bison-build.log"
    log.parent.mkdir(parents=True,exist_ok=True)
    commands = [["./configure","--prefix="+str(prefix),"--disable-nls"],["make","-j2"],["make","install"]]
    reused = binary.exists()
    if not reused:
        with log.open("w") as output:
            for command in commands:
                subprocess.run(command,cwd=source,stdout=output,stderr=subprocess.STDOUT,check=True,timeout=1800)
    version = subprocess.check_output([str(binary),"--version"],text=True,timeout=15).splitlines()[0]
    if version != "bison (GNU Bison) " + VERSION:
        raise RuntimeError("Unexpected Bison version")
    report = {"tool":"bison","version":version,"sourceURL":URL,"sourceArchiveSHA256":SHA256,
              "binarySHA256":hashlib.sha256(binary.read_bytes()).hexdigest(),"commands":commands,
              "projectLocalPrefix":str(prefix.relative_to(ROOT)),"reusedExistingLocalBuild":reused,
              "bundledInApp":False,"log":str(log.relative_to(ROOT))}
    (ROOT/"Reports/wine-build-tools.json").write_text(json.dumps(report,indent=2)+"\n")
    print(version+" available in "+str(prefix.relative_to(ROOT)))


if __name__ == "__main__":
    main()
