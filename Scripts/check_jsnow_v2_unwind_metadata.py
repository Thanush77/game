#!/usr/bin/env python3
"""Qualify owned V2 unwind metadata preservation, never unwind execution."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'Reports/local/jsnow-gta-intake-20261109'
SOURCES = ['Scripts/check_jsnow_v2_unwind_metadata.py',
    'Scripts/check_jsnow_delay_import_metadata.py', 'Scripts/generate_aot_block_replay.py',
    'jsnow/Windows/PreparedAddressSpace.h',
    *['jsnow/Compiler/'+name for name in ('PreparePE.py','PEDelayImports.py','CompileBlocks.py',
        'PrepareInstructions.py','PrepareVectorInstructions.py','PrepareFloatingInstructions.py',
        'PEMetadata.py','PEImageStorage.py','PartitionPrepared.py','PreparedUnits.py')]]
PRIMARY_SOURCES = [
    'https://github.com/llvm/llvm-project/blob/main/llvm/include/llvm/Support/Win64EH.h',
    'https://github.com/llvm/llvm-project/blob/main/llvm/lib/MC/MCWin64EH.cpp',
    'https://learn.microsoft.com/en-us/cpp/build/exception-handling-x64']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    output=parser.parse_args().output.resolve()
    if output.parent!=BASE.resolve() or output.exists():
        raise ValueError('Fresh direct child of the bounded intake Reports directory required')
    sources={name:sha(ROOT/name) for name in SOURCES}
    output.mkdir()
    proof=dict(schema='jsnow.v2-unwind-metadata-qualification/1',status='INCOMPLETE',
        sourceSHA256=sources,primaryFormatSources=PRIMARY_SOURCES,checks=[],rejectedControls=[],
        ownedPEOnly=True,originalDLLParsed=False,originalDLLExecuted=False,
        originalGameExecuted=False,decoderExecuted=False,compilerExecuted=False,
        positivePreparationPerformed=False,phoneUsed=False,runtimeChanged=False,
        unwindOpcodeSemanticsImplemented=False,exceptionDispatchImplemented=False,
        gameplayQualified=False)
    try:
        sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
        sys.path.insert(0,str(ROOT/'Scripts'))
        import PreparePE as production
        import check_jsnow_delay_import_metadata as owned
        at=owned.rva_offset
        def check(label,condition):
            if not condition:
                raise AssertionError(label)
            proof['checks'].append(label)
        def rejects(label,action):
            try:action()
            except (ValueError,UnicodeError,struct.error):proof['rejectedControls'].append(label)
            else:raise AssertionError('Invalid metadata accepted: '+label)
        def parse(raw,**options):
            return production.PE(raw,backend_imports=True,allow_exports=True,
                preserve_v2_unwind_metadata=True,**options)
        def fixture(*,version=2,slots=1,flags=0):
            raw=bytearray(owned.owned_pe(delay=False))
            struct.pack_into('<II',raw,0x98+112+3*8,0x2600,12)
            struct.pack_into('<III',raw,at(0x2600),0x1000,0x1001,0x2700)
            extent=(4+slots*2+3)&~3
            offset=at(0x2700)
            raw[offset:offset+extent]=bytes(extent)
            raw[offset:offset+4]=bytes([(flags<<3)|version,0,slots,0])
            # V2 EPILOG slots share the ordinary 2-byte array storage. These
            # bytes are retained as opaque metadata; no opcode is interpreted.
            raw[offset+4:offset+4+slots*2]=b'\x01\x16'*slots
            if slots%2:raw[offset+4+slots*2:offset+extent]=b'\xa5\x5a'
            if flags&4:
                struct.pack_into('<III',raw,offset+extent,0x1000,0x1001,0x2740)
                raw[at(0x2740):at(0x2740)+4]=b'\x01\0\0\0'
            elif flags:
                struct.pack_into('<I',raw,offset+extent,0x1010)
            return bytes(raw)
        raw=fixture();(output/'owned-v2-unwind.dll').write_bytes(raw)
        pe=parse(raw);metadata=pe.v2_unwind_metadata
        check('separate-V2-summary',metadata['schema']=='jsnow.preserved-v2-unwind-metadata/1' and
            metadata['version2RecordCount']==metadata['validatedRecordCount']==metadata['runtimeFunctionCount']==1)
        check('small-unchanged-bounds',metadata['maximumChainDepth']==32 and metadata['maximumRuntimeFunctions']==1024 and
            pe.maximum_image_bytes==16*1024*1024 and pe.maximum_relocations==4096)
        check('no-opcode-or-handler-semantics-claimed',metadata['unwindOpcodeSemanticsImplemented'] is
            metadata['exceptionDispatchImplemented'] is metadata['languageSpecificPayloadInterpreted'] is False)
        row=metadata['records'][0]
        check('odd-code-slot-array-rounded-with-original-padding',row['structuralBytes']==8 and row['unwindCodeSlots']==1 and
            row['SHA256']==hashlib.sha256(raw[at(0x2700):at(0x2700)+8]).hexdigest())
        expected=bytearray(0x4000);expected[:0x200]=raw[:0x200]
        expected[0x1000:0x1200]=raw[0x200:0x400]
        expected[owned.DATA_RVA:owned.DATA_RVA+owned.DATA_RAW_BYTES]=raw[owned.DATA_OFFSET:]
        plain=production.PE(owned.owned_pe(delay=False),True,allow_exports=True)
        check('whole-original-image-imports-and-roots-preserved',pe.raw==raw and pe.image==expected and
            pe.imports==plain.imports and pe.code_roots==plain.code_roots)
        original_state=(bytes(pe.image),pe.raw,deepcopy(pe.imports),set(pe.code_roots),deepcopy(metadata))
        pe.read_unwind_metadata()
        check('repeat-validation-is-observational',original_state==(bytes(pe.image),pe.raw,pe.imports,pe.code_roots,pe.v2_unwind_metadata))
        check('delay-and-chain-options-remain-disabled',pe.delay_imports is None and pe.unwind_metadata is None)
        for slots in (0,2,3,255):
            other=parse(fixture(slots=slots));row=other.v2_unwind_metadata['records'][0]
            check('bounded-code-slot-count-'+str(slots),row['structuralBytes']==((4+slots*2+3)&~3))
        for flags in (1,2,3):
            other=parse(fixture(flags=flags));row=other.v2_unwind_metadata['records'][0]
            check('opaque-handler-trailer-'+str(flags),row['flags']==flags and row['structuralBytes']==12 and
                other.v2_unwind_metadata['exceptionDispatchImplemented'] is False)
        v1=fixture(version=1,slots=0)
        legacy=production.PE(v1,True,allow_exports=True)
        opted=parse(v1)
        check('V1-default-layout-and-image-unchanged',legacy.image==opted.image and legacy.imports==opted.imports and
            legacy.code_roots==opted.code_roots and legacy.unwind_metadata is None and legacy.v2_unwind_metadata is None and
            opted.v2_unwind_metadata['version2RecordCount']==0)
        check('no-unwind-directory-has-no-summary',parse(owned.owned_pe(delay=False)).v2_unwind_metadata is None)
        rejects('V2-default-rejected',lambda:production.PE(raw,True,allow_exports=True))
        rejects('V2-still-rejected-by-legacy-large-profile',lambda:production.PE(raw,True,True,True))
        rejects('delay-option-does-not-admit-V2',lambda:production.PE(raw,True,allow_exports=True,preserve_delay_import_metadata=True))
        rejects('chain-option-does-not-admit-V2',lambda:production.PE(raw,True,allow_exports=True,preserve_chained_unwind_metadata=True))
        for value in (None,0,1,'true',[]):
            rejects('strict-PE-Boolean-'+repr(value),lambda value=value:production.PE(raw,True,allow_exports=True,preserve_v2_unwind_metadata=value))
        rejects('PE-requires-backend-imports',lambda:production.PE(raw,allow_exports=True,preserve_v2_unwind_metadata=True))
        rejects('PE-requires-export-profile',lambda:production.PE(raw,True,preserve_v2_unwind_metadata=True))
        rejects('PE-rejects-large-profile',lambda:production.PE(raw,True,True,True,preserve_v2_unwind_metadata=True))
        changed=bytearray(raw);struct.pack_into('<H',changed,0x84+18,0x22)
        rejects('PE-requires-DLL',lambda:parse(bytes(changed)))
        for version in (0,3,7):
            rejects('unsupported-version-'+str(version),lambda version=version:parse(fixture(version=version)))
        for flags in (5,6,7,8,31):
            rejects('unsupported-flags-'+str(flags),lambda flags=flags:parse(fixture(flags=flags)))
        for label,rva,fmt,value in (
            ('misaligned-unwind-root',0x2608,'<I',0x2701),
            ('unmapped-unwind-root',0x2608,'<I',0x4000),
            ('empty-function-extent',0x2604,'<I',0x1000),
            ('backwards-function-extent',0x2604,'<I',0x0fff)):
            changed=bytearray(raw);struct.pack_into(fmt,changed,at(rva),value)
            rejects(label,lambda changed=changed:parse(bytes(changed)))
        changed=bytearray(raw);struct.pack_into('<II',changed,at(0x2600),0x2500,0x2501)
        rejects('function-range-requires-execute-permission',lambda:parse(bytes(changed)))
        changed=bytearray(fixture(flags=1));struct.pack_into('<I',changed,at(0x2708),0x2500)
        rejects('handler-pointer-requires-execute-permission',lambda:parse(bytes(changed)))
        for label,start,size in (('misaligned-pdata',0x2601,12),('partial-pdata-row',0x2600,11),('unmapped-pdata',0x4000,12)):
            changed=bytearray(raw);struct.pack_into('<II',changed,0x98+112+3*8,start,size)
            rejects(label,lambda changed=changed:parse(bytes(changed)))
        # A V2 header at the final initialized image DWORD cannot have even
        # one code slot or a handler trailer beyond the mapped extent.
        for label,header in (('truncated-code-array',b'\x02\0\x01\0'),('truncated-handler-trailer',b'\x0a\0\0\0')):
            changed=bytearray(raw);changed.extend(bytes(0x800))
            struct.pack_into('<I',changed,0x98+240+40+16,0x2000)
            struct.pack_into('<I',changed,at(0x2608),0x3ffc)
            offset=owned.DATA_OFFSET+0x3ffc-owned.DATA_RVA;changed[offset:offset+4]=header
            rejects(label,lambda changed=changed:parse(bytes(changed)))
        # Neither option implicitly enables the other's structural feature.
        rejects('V2-option-alone-does-not-admit-chaining',lambda:parse(fixture(flags=4)))
        mixed=parse(fixture(flags=4),preserve_chained_unwind_metadata=True)
        check('V1-child-of-V2-chain-retained',mixed.v2_unwind_metadata['version2RecordCount']==1 and
            mixed.v2_unwind_metadata['validatedRecordCount']==2 and mixed.unwind_metadata['chainedRecordCount']==1)
        def v2_graph(*,nodes=32,cached_prefix=False):
            changed=bytearray(owned.chained_unwind_pe(nodes=nodes,cached_prefix=cached_prefix))
            for index in range(nodes+int(cached_prefix)):
                offset=at(0x2800+index*16);changed[offset]=(changed[offset]&~7)|2
            return bytes(changed)
        graph=parse(v2_graph(),preserve_chained_unwind_metadata=True)
        check('32-V2-chain-records-accepted',graph.v2_unwind_metadata['version2RecordCount']==32)
        rejects('33-V2-chain-records-rejected',lambda:parse(v2_graph(nodes=33),preserve_chained_unwind_metadata=True))
        rejects('cached-32-record-suffix-plus-parent-rejected',lambda:parse(v2_graph(cached_prefix=True),preserve_chained_unwind_metadata=True))
        changed=bytearray(fixture(flags=4));struct.pack_into('<I',changed,at(0x2710),0x2700)
        rejects('V2-chain-self-cycle',lambda:parse(bytes(changed),preserve_chained_unwind_metadata=True))
        changed=bytearray(fixture(flags=4));struct.pack_into('<I',changed,at(0x2710),0x2741)
        rejects('V2-chain-misaligned-child',lambda:parse(bytes(changed),preserve_chained_unwind_metadata=True))
        # The odd code-slot count puts the chain triple at2708, so its child
        # RVA is at2710. Padding bytes must not shift this interpretation.
        check('odd-slot-chain-trailer-alignment',mixed.v2_unwind_metadata['records'][0]['structuralBytes']==20)
        for count in (1024,1025):
            changed=bytearray(owned.unwind_function_limit_pe(count));changed[0x1200+0x2700-owned.DATA_RVA]=2
            if count==1024:
                check('1024-function-limit-retained',parse(bytes(changed)).v2_unwind_metadata['runtimeFunctionCount']==1024)
            else:rejects('1025-functions-rejected',lambda changed=changed:parse(bytes(changed)))
        damaged=deepcopy(pe);damaged.image[0x2700]=3
        prior=(bytes(damaged.image),deepcopy(damaged.v2_unwind_metadata),deepcopy(damaged.imports),set(damaged.code_roots))
        rejects('repeat-invalid-version-rejected',damaged.read_unwind_metadata)
        check('rejected-validation-keeps-image-summary-imports-roots',prior==
            (bytes(damaged.image),damaged.v2_unwind_metadata,damaged.imports,damaged.code_roots))
        class NoSourceReads:
            def read_bytes(self):raise AssertionError('Invalid option read the source')
        fresh=output/'must-not-exist'
        with patch.object(production,'decode_program',side_effect=AssertionError('Decoder must never run')):
            for label,options in (
                ('prepare-requires-partial',dict(backend_imports=True,allow_exports=True)),
                ('prepare-requires-backend-imports',dict(partial=True,allow_exports=True)),
                ('prepare-requires-export-profile',dict(partial=True,backend_imports=True)),
                ('prepare-rejects-large-profile',dict(partial=True,backend_imports=True,allow_exports=True,large_image=True))):
                rejects(label,lambda options=options:production.prepare(NoSourceReads(),Path('unused-decoder'),fresh,preserve_v2_unwind_metadata=True,**options))
            for value in (None,0,1,'true',[]):
                rejects('strict-prepare-Boolean-'+repr(value),lambda value=value:production.prepare(NoSourceReads(),Path('unused-decoder'),fresh,preserve_v2_unwind_metadata=value))
        check('rejected-options-do-not-create-preparation-output',not fresh.exists())
        proof['sourceAfterSHA256']={name:sha(ROOT/name) for name in SOURCES}
        check('entire-source-closure-unchanged',proof['sourceAfterSHA256']==sources)
        for name in SOURCES:
            staged=output/'sources'/name;staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes((ROOT/name).read_bytes())
        proof.update(status='OWNED_V2_UNWIND_METADATA_DEFAULTS_BOUNDS_AND_BYTE_PRESERVATION_CHECKED_NOT_EXCEPTION_DISPATCH',
            v2UnwindMetadata=metadata,checkCount=len(proof['checks']),rejectedControlCount=len(proof['rejectedControls']),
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
