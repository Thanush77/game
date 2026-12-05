"""Bounded PE export semantics independent of compiler instruction discovery."""
from copy import deepcopy
import struct
from PEMetadata import export_metadata
from PreparePE import PE


def check_exports(raw):
    checks=[]
    def check(name,value):
        assert value,name
        checks.append(name)
    def rejects(name,operation):
        try:operation()
        except (ValueError,UnicodeError):checks.append(name)
        else:raise AssertionError(name)
    rejects('exports require opt-in',lambda:PE(raw,True))
    pe=PE(raw,True,allow_exports=True)
    exports=pe.exports['entries']
    check('real DLL classified',pe.is_dll)
    check('real code/data/forwarder/hole types',set(e['kind'] for e in exports)=={'code','data','forwarder','hole'})
    check('ordinal-only real export',any(e['kind']=='code' and not e['names'] for e in exports))
    check('only code exports become roots',all((e['rva'] in pe.code_roots)==(e['kind']=='code') for e in exports if e['rva']))
    start,size=pe.directories[0]
    def mutation(name,offset,fmt,value):
        changed=deepcopy(pe);struct.pack_into(fmt,changed.image,start+offset,value)
        rejects(name,lambda:export_metadata(changed))
    mutation('reserved flags',0,'<I',1)
    mutation('function cap',20,'<I',4097)
    mutation('name cap',24,'<I',4097)
    mutation('ordinal overflow',16,'<I',0xffffffff)
    mutation('missing address table',28,'<I',0)
    mutation('unmapped address table',28,'<I',len(pe.image)-1)
    changed=deepcopy(pe);changed.directories[0]=(start,39)
    rejects('short export directory',lambda:export_metadata(changed))
    _,_,_,_,_,base,count,names,eat,ptr,ordinals=struct.unpack('<IIHHIIIIIII',pe.read(start,40))
    changed=deepcopy(pe);struct.pack_into('<H',changed.image,ordinals,count)
    rejects('out-of-table name ordinal',lambda:export_metadata(changed))
    changed=deepcopy(pe);changed.image[ptr+4:ptr+8]=changed.image[ptr:ptr+4]
    rejects('duplicate/unsorted name',lambda:export_metadata(changed))
    changed=deepcopy(pe);struct.pack_into('<I',changed.image,eat,len(pe.image)+4096)
    rejects('unmapped target',lambda:export_metadata(changed))
    changed=deepcopy(pe);struct.pack_into('<I',changed.image,eat,0)
    rejects('named empty address slot',lambda:export_metadata(changed))
    changed=deepcopy(pe);struct.pack_into('<I',changed.image,start+12,len(pe.image)+4096)
    rejects('unmapped module name',lambda:export_metadata(changed))
    forwarded=next(e for e in exports if e['kind']=='forwarder')
    changed=deepcopy(pe);changed.image[forwarded['rva']:start+size]=b'X'*(start+size-forwarded['rva'])
    rejects('forwarder must terminate inside directory',lambda:export_metadata(changed))
    for text in (b'KERNEL32.#0\0',b'KERNEL32.#65536\0',b'KERNEL32.#X\0',b'NoDot\0',b'KERNEL32.\0',b'\xff\0'):
        changed=deepcopy(pe);changed.image[forwarded['rva']:forwarded['rva']+len(text)]=text
        rejects('invalid forwarder '+repr(text),lambda:export_metadata(changed))
    changed=deepcopy(pe);text=b'KERNEL32.#42\0'
    changed.image[forwarded['rva']:forwarded['rva']+len(text)]=text
    check('ordinal forwarder retained without resolving',next(e for e in export_metadata(changed)['entries']if e['kind']=='forwarder')['forwarder']=='KERNEL32.#42')
    # Permit two distinct sorted names referring to one address-table slot.
    changed=deepcopy(pe);first=struct.unpack_from('<H',pe.image,ordinals)[0]
    struct.pack_into('<H',changed.image,ordinals+2,first)
    e=export_metadata(changed)['entries'][first]
    check('name aliases retained',len(e['names'])==2)
    rejects('export metadata cannot execute',lambda:pe.read(start,1,5))
    check('raw bytes unchanged',raw==pe.raw)
    return {'checks':checks,'exportCount':len(exports),'ordinalBase':base,'exports':exports}
