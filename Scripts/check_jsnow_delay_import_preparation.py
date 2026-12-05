#!/usr/bin/env python3
"""Prepare owned delay-import fixtures with the real decoder; compile ARM64 only."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'Reports/local/jsnow-gta-intake-20261109'
DECODER = ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
DECODER_SHA256 = 'b6cd58a90511c0785a804caf12f860600c4bb7c37f6e9c69312483fe415ecf5d'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qualification', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out, qualified = args.output.resolve(), args.qualification.resolve()
    if out.parent != BASE or out.exists():
        raise ValueError('Fresh intake report directory required')
    qualified.relative_to(BASE)
    q = json.loads(qualified.read_bytes())
    if q['status'] != 'OWNED_DELAY_IMPORT_METADATA_DEFAULTS_BOUNDS_AND_BYTE_PRESERVATION_CHECKED_NOT_RUNTIME_LOADING':
        raise ValueError('Owned format qualification required')
    sources = {**q['sourceSHA256'], 'Scripts/check_jsnow_delay_import_preparation.py': sha(Path(__file__))}
    if any(sha(ROOT/n) != h for n,h in sources.items()) or sha(DECODER) != DECODER_SHA256:
        raise ValueError('Qualified source/decoder changed')
    fixture = qualified.parent/'owned-delay.dll'
    if sha(fixture) != q['ownedInputSHA256']:
        raise ValueError('Owned input changed')
    busy = {'xcodebuild','clang','clang++','swiftc','swift-frontend','make','cmake','ld'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='], text=True).splitlines()):
        raise ValueError('Build lane busy')
    sys.path.insert(0, str(ROOT/'jsnow/Compiler'))
    from PreparePE import prepare
    out.mkdir(mode=0o700)
    proof = dict(status='INCOMPLETE', sourceSHA256=sources,
        startedUTC=datetime.now(timezone.utc).isoformat(),
        qualificationSHA256=sha(qualified), decoderSHA256=sha(DECODER),
        commands=[], fixtures=[], ownedPEOnly=True, originalGameExecuted=False,
        originalDLLExecuted=False, generatedCodeExecuted=False, phoneUsed=False,
        runtimeChanged=False, runtimeDelayLoadingImplemented=False,
        arm64CompilationOnly=True, gameplayQualified=False)
    lane = ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW OWNED DELAY PREPARATION sole sequential lane '+out.name+'\n')
    def run(command, label):
        command = list(map(str, command)); proof['commands'].append(command)
        r = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
        (out/(label+'.log')).write_text(r.stdout+r.stderr)
        r.check_returncode()
        return r.stdout
    try:
        sdk = run(['xcrun','--sdk','iphoneos','--show-sdk-path'], 'sdk').strip()
        for name, expected in (('return','return'), ('delay-tail','unsupported')):
            raw = bytearray(fixture.read_bytes())
            if name == 'delay-tail':
                # Owned code only: JMP through the original delay IAT at RVA2480.
                raw[0x200:0x206] = b'\xff\x25'+struct.pack('<i',0x2480-0x1006)
            source = out/(name+'.dll'); source.write_bytes(raw)
            destination = out/(name+'-prepared')
            manifest = prepare(source, DECODER, destination, backend_imports=True,
                partial=True, allow_exports=True, program_namespace='jn_owned_'+name.replace('-','_'),
                preserve_delay_import_metadata=True, preserve_chained_unwind_metadata=True)
            assert manifest['operations'][0x1000]['control'] == expected
            assert list(manifest['imports']) == [0x20a0]
            assert manifest['delayImports']['symbolCount'] == 2
            assert manifest['delayImportRuntimeResolutionImplemented'] is False
            assert manifest['chainedUnwindMetadataPreserved'] is True
            assert manifest['exceptionDispatchImplemented'] is False
            assert not any(0x2480 <= address < 0x2498 for address in manifest['operations'])
            if expected == 'unsupported':
                assert manifest['unsupportedInstructions'] == [{'rva':0x1000,'bytes':raw[0x200:0x206].hex()}]
            for i,name_in_manifest in enumerate(manifest['translationUnits'] or {'PreparedProgram.c':None}):
                run(['xcrun','clang','-std=c11','-O1','-Wall','-Wextra','-Werror',
                    '-target','arm64-apple-ios18.0','-isysroot',sdk,'-I',ROOT/'jsnow/Windows',
                    '-c',destination/name_in_manifest,'-o',out/(name+'-'+str(i)+'.o')],name+'-compile-'+str(i))
            assert source.read_bytes() == raw
            proof['fixtures'].append(dict(name=name, inputSHA256=sha(source),
                manifestSHA256=sha(destination/'manifest.json'),
                instructionCount=manifest['reachableInstructions'],
                entryControl=expected, unsupportedInstructions=manifest['unsupportedInstructions']))
        if any(sha(ROOT/n) != h for n,h in sources.items()):
            raise ValueError('Qualified source changed during preparation')
        proof['status'] = 'OWNED_DELAY_METADATA_REAL_DECODER_AND_ARM64_COMPILATION_CHECKED_UNRESOLVED_TAIL_STOPS'
        proof['artifactSHA256'] = {str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
    except BaseException as error:
        proof['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        proof['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a') as f:
            f.write('JSNOW OWNED DELAY PREPARATION DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'fixtures':proof['fixtures']}))


if __name__ == '__main__':
    main()
