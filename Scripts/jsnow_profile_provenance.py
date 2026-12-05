"""Verify current sources or their specifically sealed pre-profile versions."""
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify(folder,record):
    for n,d in record.get('artifactSHA256',{}).items():assert sha(folder/n)==d,n
    choices={'jsnow/Compiler/PreparePE.py':'code-window-capacity-before-v1',
        'jsnow/Compiler/PrepareInstructions.py':'memory-divide-before-v1',
        'Scripts/replay_jsnow_vm_forwarder.py':'vm-forwarder-driver-before-v2',
        'jsnow/Windows/PreparedAddressSpace.h':'vm-profile-before-v1'}
    for n,d in record['sourceSHA256'].items():
        if sha(ROOT/n)!=d:
            assert n in choices,n
            frozen=BASE/choices[n];index=json.loads((frozen/'manifest.json').read_bytes())
            assert index['filesSHA256'][n]==sha(frozen/n)==d,n
            if n=='jsnow/Compiler/PreparePE.py':assert index['priorCaptureSHA256']==sha(BASE/'gta-memory-divide-startup-v1/receipt.json')
            if n=='jsnow/Windows/PreparedAddressSpace.h':assert index['priorCaptureSHA256']==sha(BASE/'gta-second-pool-startup-v1/receipt.json')
        if(folder/'sources'/n).exists():assert sha(folder/'sources'/n)==d,n
