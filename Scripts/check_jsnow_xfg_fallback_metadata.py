#!/usr/bin/env python3
"""Check owned disabled-XFG fallback metadata, never XFG/code execution."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
SOURCES=['Scripts/check_jsnow_xfg_fallback_metadata.py',
    'Scripts/check_jsnow_delay_import_metadata.py','Scripts/generate_aot_block_replay.py',
    'jsnow/Windows/PreparedAddressSpace.h',
    *['jsnow/Compiler/'+name for name in ('PreparePE.py','PEDelayImports.py','PEDataRelocations.py','CompileBlocks.py',
        'PrepareInstructions.py','PrepareVectorInstructions.py','PrepareFloatingInstructions.py',
        'PEMetadata.py','PEImageStorage.py','PartitionPrepared.py','PreparedUnits.py')]]
CONFIG=0x2800
CELLS=(0x2a00,0x2a08,0x2a10)
TARGETS=(0x1010,0x1050,0x1050)
FIELDS=('GuardXFGCheckFunctionPointer','GuardXFGDispatchFunctionPointer',
        'GuardXFGTableDispatchFunctionPointer')
STATUS='OWNED_DISABLED_XFG_FALLBACK_METADATA_PRESERVED_NOT_XFG_SECURITY_OR_EXECUTION'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    output=parser.parse_args().output.resolve()
    if output.parent!=BASE.resolve() or output.exists():
        raise ValueError('Fresh direct child of bounded intake Reports required')
    sources={name:sha(ROOT/name) for name in SOURCES}
    output.mkdir()
    proof=dict(schema='jsnow.xfg-fallback-metadata-qualification/1',status='INCOMPLETE',
        sourceSHA256=sources,checks=[],rejectedControls=[],
        primaryFormatSources=[
            'https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-image_load_config_directory64',
            'https://raw.githubusercontent.com/llvm/llvm-project/main/llvm/include/llvm/Object/COFF.h',
            'https://learn.microsoft.com/en-us/windows/win32/secbp/pe-metadata'],
        ownedPEOnly=True,originalDLLParsed=False,originalDLLExecuted=False,
        originalGameExecuted=False,decoderExecuted=False,compilerExecuted=False,
        positivePreparationPerformed=False,phoneUsed=False,runtimeChanged=False,
        XFGSecurityEnforcementImplemented=False,exceptionDispatchImplemented=False,
        fallbackCodeExecutionQualified=False,pointerCellsRewritten=False,gameplayQualified=False)
    try:
        sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
        sys.path.insert(0,str(ROOT/'Scripts'))
        import PreparePE as production
        import PEMetadata as metadata
        import check_jsnow_delay_import_metadata as owned
        at=owned.rva_offset;base=owned.BASE_ADDRESS
        def check(label,condition):
            if not condition:raise AssertionError(label)
            proof['checks'].append(label)
        def rejects(label,action):
            try:action()
            except (ValueError,UnicodeError,struct.error):proof['rejectedControls'].append(label)
            else:raise AssertionError('Invalid fallback metadata accepted: '+label)
        def put(raw,rva,fmt,*values):
            struct.pack_into(fmt,raw,at(rva),*values)
        def fixture(*,active=True,delay=False,config=CONFIG,rx_delay=False):
            raw=bytearray(owned.rx_metadata_pe() if rx_delay else owned.owned_pe(delay=delay))
            struct.pack_into('<II',raw,0x98+112+10*8,config,304)
            offset=at(config);raw[offset:offset+304]=bytes(304)
            put(raw,config,'<I',304)
            put(raw,config+88,'<Q',base+0x2b00);put(raw,0x2b00,'<Q',0x2b992ddfa232)
            put(raw,config+112,'<QQQQ',base+0x2a18,base+0x2a20,0,0)
            put(raw,config+144,'<I',0x100)
            put(raw,0x2a18,'<Q',base+0x1010);put(raw,0x2a20,'<Q',base+0x1020)
            for cell,target in zip(CELLS,TARGETS,strict=True):put(raw,cell,'<Q',base+target)
            for number,cell in enumerate(CELLS):
                put(raw,config+280+number*8,'<Q',base+cell if active else 0)
            raw[at(0x1050)]=0xc3
            return bytes(raw)
        def parse(raw,**options):
            return production.PE(raw,backend_imports=True,allow_exports=True,
                preserve_xfg_fallback_metadata=True,**options)
        def cell_section(raw,flags):
            """Independently add a single owned cell in a distinct section."""
            changed=bytearray(raw);disk=len(changed);changed.extend(bytes(0x200))
            struct.pack_into('<H',changed,0x86,3)
            struct.pack_into('<I',changed,0x98+56,0x6000)
            section=0x98+240+2*40
            changed[section:section+8]=b'.cells\0\0'
            struct.pack_into('<4I',changed,section+8,0x200,0x5000,0x200,disk)
            struct.pack_into('<I',changed,section+36,flags)
            struct.pack_into('<Q',changed,disk,base+0x1050)
            put(changed,CONFIG+280,'<Q',base+0x5000)
            return bytes(changed)
        def expected_image(raw):
            result=bytearray(0x4000);result[:0x200]=raw[:0x200]
            result[0x1000:0x1200]=raw[0x200:0x400]
            result[owned.DATA_RVA:owned.DATA_RVA+owned.DATA_RAW_BYTES]=raw[owned.DATA_OFFSET:]
            return result
        raw=fixture();(output/'owned-xfg-fallback.dll').write_bytes(raw)
        pe=parse(raw);summary=pe.load_configuration['xfgFallbackMetadata']
        plain=production.PE(fixture(active=False),True,allow_exports=True)
        check('whole-raw-mapped-image-and-static-imports-preserved',pe.raw==raw and
            pe.image==expected_image(raw) and pe.imports==plain.imports)
        check('exact-three-field-layout-and-original-indirection',[
            (r['field'],r['fieldOffset'],r['cell'],r['cellRVA'],r['target'],r['targetRVA'],r['initialCellHex'])
            for r in summary['pointers']]==[
            (name,280+i*8,base+cell,cell,base+target,target,struct.pack('<Q',base+target).hex())
            for i,(name,cell,target) in enumerate(zip(FIELDS,CELLS,TARGETS,strict=True))])
        check('only-original-fallback-targets-added',pe.code_roots==plain.code_roots|{0x1050})
        check('shared-check-and-dispatch-targets-accepted',summary['pointers'][0]['target']==
            pe.load_configuration['guardPointers'][0]['target'] and
            summary['pointers'][1]['target']==summary['pointers'][2]['target'])
        check('post-parse-alias-validation-completed',summary['postParseAliasesValidated'] is True and
            pe.xfg_fallback_data_ranges==[(CONFIG,CONFIG+304),
                (0x2a00,0x2a08),(0x2a08,0x2a10),(0x2a10,0x2a18),(0x2a18,0x2a20),(0x2a20,0x2a28)])
        check('security-and-execution-claims-stay-false',all(summary[name] is False for name in
            ('XFGEnabled','XFGSecurityEnforcementImplemented','fallbackCodeExecutionQualified','pointerCellsRewritten')))
        state=(bytes(pe.image),pe.raw,deepcopy(pe.imports),set(pe.code_roots),deepcopy(pe.load_configuration),
            list(pe.xfg_fallback_data_ranges))
        metadata.finalize_xfg_fallback_metadata(pe)
        check('successful-repeat-is-observational',state==(bytes(pe.image),pe.raw,pe.imports,
            pe.code_roots,pe.load_configuration,pe.xfg_fallback_data_ranges))
        inactive=parse(fixture(active=False))
        check('zero-optional-fields-add-no-roots',inactive.code_roots==plain.code_roots and
            inactive.load_configuration['xfgFallbackMetadata']['pointers']==[])
        check('default-metadata-shape-unchanged','xfgFallbackMetadata' not in plain.load_configuration and
            plain.load_configuration==dict(bytes=304,securityCookie=base+0x2b00,guardFlags=0x100,
                guardPointers=[dict(cell=base+0x2a18,target=base+0x1010),
                               dict(cell=base+0x2a20,target=base+0x1020)],nativeTargetValidation=True))
        check('no-loadconfig-remains-none',parse(owned.owned_pe(delay=False)).load_configuration is None)
        combined=parse(fixture(delay=True),preserve_delay_import_metadata=True)
        check('separate-delay-metadata-unchanged',combined.delay_imports['symbolCount']==2 and
            combined.load_configuration['xfgFallbackMetadata']['postParseAliasesValidated'])
        readonly=bytearray(raw)
        struct.pack_into('<I',readonly,0x98+240+40+36,0x40000040)
        put(readonly,CONFIG+88,'<Q',0)
        check('read-only-nonexecute-cells-accepted',parse(bytes(readonly)).load_configuration[
            'xfgFallbackMetadata']['postParseAliasesValidated'])
        check('separate-readable-cell-section-accepted',parse(cell_section(raw,0x40000040)).load_configuration[
            'xfgFallbackMetadata']['pointers'][0]['cellRVA']==0x5000)
        rejects('unreadable-cell-section-rejected',lambda:parse(cell_section(raw,0x80000040)))
        rx=fixture(config=0x10c0)
        rxpe=parse(rx)
        check('RX-loadconfig-is-preserved-as-data',rxpe.image==expected_image(rx))
        for label,rva,length in (('RX-loadconfig-excluded',0x10c0,1),
                                 ('crossing-RX-loadconfig-excluded',0x10bf,2),
                                 ('pointer-cell-excluded',CELLS[0],1)):
            rejects(label,lambda rva=rva,length=length:rxpe.read(rva,length,5))
        rejects('active-fields-default-rejected',lambda:production.PE(raw,True,allow_exports=True))
        for value in (None,0,1,'true',[]):
            rejects('strict-PE-Boolean-'+repr(value),lambda value=value:production.PE(raw,True,
                allow_exports=True,preserve_xfg_fallback_metadata=value))
        rejects('requires-backend-imports',lambda:production.PE(raw,allow_exports=True,preserve_xfg_fallback_metadata=True))
        rejects('requires-export-profile',lambda:production.PE(raw,True,preserve_xfg_fallback_metadata=True))
        rejects('rejects-large-profile',lambda:production.PE(raw,True,True,True,preserve_xfg_fallback_metadata=True))
        changed=bytearray(raw);struct.pack_into('<H',changed,0x84+18,0x22)
        rejects('requires-DLL',lambda:parse(bytes(changed)))
        for size in (281,287,289,295,297,303):
            changed=bytearray(raw);put(changed,CONFIG,'<I',size)
            rejects('partial-field-size-'+str(size),lambda changed=changed:parse(bytes(changed)))
        for size in (95,100,305,313,321):
            changed=bytearray(raw);put(changed,CONFIG,'<I',size)
            rejects('malformed-declared-size-'+str(size),lambda changed=changed:parse(bytes(changed)))
        changed=bytearray(raw);struct.pack_into('<II',changed,0x98+112+10*8,CONFIG,300)
        rejects('directory-shorter-than-declared-size',lambda:parse(bytes(changed)))
        for field in range(3):
            for label,value in (('null-target',0),('external-target',0x7fff12345678),
                                ('nonexecute-target',base+0x2b20),('unmapped-target',base+0x1800)):
                changed=bytearray(raw);put(changed,CELLS[field],'<Q',value)
                rejects(str(field)+'-'+label,lambda changed=changed:parse(bytes(changed)))
            for label,value in (('header-cell',base+0x100),('unaligned-cell',base+0x2a01),
                                ('unmapped-cell',base+0x4000),('foreign-cell',0x7fff12345678)):
                changed=bytearray(raw);put(changed,CONFIG+280+field*8,'<Q',value)
                rejects(str(field)+'-'+label,lambda changed=changed:parse(bytes(changed)))
        changed=bytearray(raw);put(changed,CONFIG+280,'<Q',base+0x10b0);put(changed,0x10b0,'<Q',base+0x1050)
        rejects('RX-pointer-cell-rejected',lambda:parse(bytes(changed)))
        changed=bytearray(raw);put(changed,CONFIG+288,'<Q',base+CELLS[0])
        rejects('distinct-fields-cannot-reuse-one-cell',lambda:parse(bytes(changed)))
        changed=bytearray(raw);put(changed,CONFIG+280,'<Q',base+0x2a18)
        rejects('cell-cannot-alias-classic-guard-cell',lambda:parse(bytes(changed)))
        changed=bytearray(raw);put(changed,CONFIG+280,'<Q',base+CONFIG+8);put(changed,CONFIG+8,'<Q',base+0x1050)
        rejects('cell-cannot-alias-own-loadconfig',lambda:parse(bytes(changed)))
        changed=bytearray(raw);put(changed,CONFIG+88,'<Q',base+CELLS[0])
        rejects('cell-cannot-alias-cookie',lambda:parse(bytes(changed)))
        for slot in (0x20a0,0x20a8):
            changed=bytearray(raw);put(changed,CONFIG+280,'<Q',base+slot);put(changed,slot,'<Q',base+0x1050)
            rejects('cell-cannot-alias-IAT-or-terminator-'+hex(slot),lambda changed=changed:parse(bytes(changed)))
        for label,first,end,index,callbacks in (
            ('index',0,0,base+CELLS[0],0),
            ('template',base+CELLS[0],base+CELLS[0]+8,base+0x2d00,0),
            ('callback-table',0,0,base+0x2d00,base+0x2d40)):
            changed=bytearray(raw);struct.pack_into('<II',changed,0x98+112+9*8,0x2c00,40)
            put(changed,0x2c00,'<QQQQII',first,end,index,callbacks,0,0)
            if callbacks:
                put(changed,CONFIG+280,'<Q',callbacks)
                put(changed,0x2d40,'<QQ',base+0x1050,0)
            rejects('cell-cannot-alias-TLS-'+label,lambda changed=changed:parse(bytes(changed)))
        changed=bytearray(rx);put(changed,CELLS[0],'<Q',base+0x10c0)
        rejects('target-cannot-alias-RX-loadconfig',lambda:parse(bytes(changed)))
        changed=bytearray(fixture(rx_delay=True));put(changed,CELLS[0],'<Q',base+0x10d8)
        rejects('target-cannot-alias-RX-delay-metadata',lambda:parse(bytes(changed),preserve_delay_import_metadata=True))
        for flags in (0x800100,0x400100,0x200100,0x500,0x200,0xffffffff):
            changed=bytearray(raw);put(changed,CONFIG+144,'<I',flags)
            rejects('unsupported-guard-flags-'+hex(flags),lambda changed=changed:parse(bytes(changed)))
        for offset in (96,104,160,168,176,184,192,200,208,216,224,232,248,256,264,272,304,312):
            changed=bytearray(raw);put(changed,CONFIG,'<I',320)
            struct.pack_into('<II',changed,0x98+112+10*8,CONFIG,320)
            put(changed,CONFIG+offset,'<Q',1)
            rejects('other-active-field-'+str(offset),lambda changed=changed:parse(bytes(changed)))
        # Exercise the finalizer itself after a coherent parse, not a copied
        # alias model. Each rejection leaves all prior state observational.
        for label,mutate in (
            ('changed-cell',lambda p:struct.pack_into('<Q',p.image,CELLS[0],base+0x1020)),
            ('changed-directory',lambda p:struct.pack_into('<I',p.image,CONFIG+144,0x800100)),
            ('new-IAT-overlap',lambda p:p.import_data_ranges.append((CELLS[0],CELLS[0]+8))),
            ('new-export-overlap',lambda p:p.export_data_ranges.append((CELLS[1],CELLS[1]+8))),
            ('new-delay-overlap',lambda p:p.delay_import_data_ranges.append((CELLS[2],CELLS[2]+8))),
        ):
            damaged=deepcopy(pe);mutate(damaged)
            prior=(bytes(damaged.image),set(damaged.code_roots),deepcopy(damaged.load_configuration),
                   list(damaged.xfg_fallback_data_ranges),deepcopy(damaged.imports))
            rejects('finalizer-'+label,lambda damaged=damaged:metadata.finalize_xfg_fallback_metadata(damaged))
            check('atomic-rejection-'+label,prior==(bytes(damaged.image),damaged.code_roots,
                damaged.load_configuration,damaged.xfg_fallback_data_ranges,damaged.imports))
        damaged=deepcopy(pe);struct.pack_into('<Q',damaged.image,CONFIG+96,1)
        prior=(bytes(damaged.image),set(damaged.code_roots),deepcopy(damaged.load_configuration))
        rejects('initial-parser-unsupported-field-is-atomic',lambda:metadata.load_configuration(damaged))
        check('initial-parser-rejection-preserves-state',prior==
            (bytes(damaged.image),damaged.code_roots,damaged.load_configuration))
        class NoSourceReads:
            def read_bytes(self):raise AssertionError('Invalid option read source bytes')
        fresh=output/'must-not-exist'
        with patch.object(production,'decode_program',side_effect=AssertionError('Decoder must never run')):
            for label,options in (
                ('partial',dict(backend_imports=True,allow_exports=True)),
                ('backend',dict(partial=True,allow_exports=True)),
                ('exports',dict(partial=True,backend_imports=True)),
                ('large',dict(partial=True,backend_imports=True,allow_exports=True,large_image=True))):
                rejects('prepare-requires-'+label,lambda options=options:production.prepare(NoSourceReads(),
                    Path('unused-decoder'),fresh,preserve_xfg_fallback_metadata=True,**options))
            for value in (None,0,1,'true',[]):
                rejects('strict-prepare-Boolean-'+repr(value),lambda value=value:production.prepare(NoSourceReads(),
                    Path('unused-decoder'),fresh,preserve_xfg_fallback_metadata=value))
        check('option-rejections-before-source-output-and-decoder',not fresh.exists())
        check('small-image-relocation-and-root-bounds-unchanged',pe.maximum_image_bytes==16*1024*1024 and
            pe.maximum_relocations==4096 and pe.maximum_unwind_functions==1024)
        proof['sourceAfterSHA256']={name:sha(ROOT/name) for name in SOURCES}
        check('entire-source-closure-unchanged',proof['sourceAfterSHA256']==sources)
        for name in SOURCES:
            staged=output/'sources'/name;staged.parent.mkdir(parents=True,exist_ok=True)
            staged.write_bytes((ROOT/name).read_bytes())
        proof.update(status=STATUS,xfgFallbackMetadata=summary,
            checkCount=len(proof['checks']),rejectedControlCount=len(proof['rejectedControls']),
            ownedInputSHA256=hashlib.sha256(raw).hexdigest(),
            artifactSHA256={str(path.relative_to(output)):sha(path) for path in output.rglob('*') if path.is_file()})
    except BaseException as error:
        proof['status']='INCOMPLETE';proof['failure']=type(error).__name__+': '+str(error)
        raise
    finally:
        (output/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps({key:proof[key] for key in ('status','checkCount','rejectedControlCount')}))


if __name__=='__main__':
    main()
