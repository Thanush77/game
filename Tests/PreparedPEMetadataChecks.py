#!/usr/bin/env python3
"""Regression checks for real-game metadata and bounded switch discovery."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "jsnow/Compiler"))
from PreparePE import PE,relative_switch_bound,reserved_address_ranges
from PEMetadata import resource_metadata,load_configuration

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--game",type=Path,required=True)
parser.add_argument("--prior-manifest",type=Path,required=True)
parser.add_argument("--decoder",type=Path,required=True)
parser.add_argument("--current-manifest",type=Path,required=True)
args=parser.parse_args()
raw=args.game.read_bytes();pe=PE(raw,True);checks=[]
def check(name,condition):
    if not condition:raise AssertionError(name)
    checks.append(name)
def rejects(name,operation):
    try:operation()
    except (ValueError,UnicodeError):checks.append(name)
    else:raise AssertionError(name)

check("real resources retained",len(pe.resources)==4 and any(r["type"]==14 and r["identifier"]==108 for r in pe.resources))
check("real guard pointers retained",len(pe.load_configuration["guardPointers"])==2 and pe.load_configuration["nativeTargetValidation"])
check("disjoint shared address regions",len(reserved_address_ranges())==5)
changed=deepcopy(pe);start,size=changed.directories[2]
struct.pack_into("<I",changed.image,start+20,0x80000000)
rejects("resource cycle",lambda:resource_metadata(changed))
changed=deepcopy(pe);changed.directories[2]=(start,15)
rejects("truncated resource metadata",lambda:resource_metadata(changed))
changed=deepcopy(pe);start,_=changed.directories[10]
struct.pack_into("<I",changed.image,start+144,0x500)
rejects("unimplemented guard metadata",lambda:load_configuration(changed))
changed=deepcopy(pe);cell=changed.load_configuration["guardPointers"][0]["cell"]-changed.base
struct.pack_into("<Q",changed.image,cell,changed.base)
rejects("non-code guard target",lambda:load_configuration(changed))
changed=bytearray(raw);optional=struct.unpack_from("<I",raw,0x3c)[0]+24
struct.pack_into("<Q",changed,optional+24,0x72000000)
rejects("game image aliases heap",lambda:PE(changed,True))

prior=json.loads(args.prior_manifest.read_text())
operations={int(k):v for k,v in prior["operations"].items()}
occupied={b:a for a,o in operations.items() for b in range(a,a+o["length"])}
counts=[]
for address,operation in operations.items():
    if "switchTargets" not in operation:continue
    add=occupied[address-1];load=occupied[add-1];table=occupied[load-1]
    count=relative_switch_bound(operations,occupied,table,operations[load]["index"])
    check("prior game switch "+hex(address),count in (7,10,61));counts.append(count)
    changed=deepcopy(operations)
    for position in range(table-20,table):
        if position in changed and changed[position]["opcode"] in (0x77,0x187):changed[position]["opcode"]=0x76
    check("unproven bound rejected "+hex(address),relative_switch_bound(changed,occupied,table,operations[load]["index"]) is None)
check("all prior switch shapes covered",sorted(counts)==[7,10,61])
current=json.loads(args.current_manifest.read_text())
current_ops={int(k):v for k,v in current["operations"].items()}
current_occupied={b:a for a,o in current_ops.items() for b in range(a,a+o["length"])}
check("real C++ TLS register-copy bound",relative_switch_bound(current_ops,current_occupied,0xc264,0)==4)
changed=deepcopy(current_ops);changed[0xc262]["width"]=8
check("unbounded high register bits rejected",relative_switch_bound(changed,current_occupied,0xc264,0) is None)
check("unbounded adjacent demangler table unresolved",current_ops[0x2227e]["switchEntryCount"] is None)

codes=[o["bytes"] for o in list(operations.values())[:48]]
single=[json.loads(subprocess.check_output([args.decoder,"--one",code],text=True)) for code in codes]
stream=subprocess.run([args.decoder,"--stream"],input="\n".join(codes)+"\n",capture_output=True,text=True,check=True)
check("stream matches independent decodes",single==[json.loads(line) for line in stream.stdout.splitlines()])
for value in ("f\n","zz\n","90"*16+"\n","90"):
    result=subprocess.run([args.decoder,"--stream"],input=value,capture_output=True,text=True)
    check("malformed decoder request "+repr(value),result.returncode!=0)
print(json.dumps({"passed":True,"checks":checks,"gameSHA256":hashlib.sha256(raw).hexdigest(),
    "priorManifestSHA256":hashlib.sha256(args.prior_manifest.read_bytes()).hexdigest(),
    "currentManifestSHA256":hashlib.sha256(args.current_manifest.read_bytes()).hexdigest(),
    "decoderSHA256":hashlib.sha256(args.decoder.read_bytes()).hexdigest()}))
