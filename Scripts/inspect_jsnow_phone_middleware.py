#!/usr/bin/env python3
"""Inspect exact recovered phone DLL metadata; never load or execute a DLL."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import PE, relocated_preparation_view


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relocation_inventory(pe):
    """Read-only placement evidence, including a parser's validated prefix.

    read_relocations runs before load-configuration validation. An incomplete
    parser object can therefore describe these exact cells without admitting
    the DLL or claiming that its remaining metadata is supported.
    """
    directory = pe.directories.get(5)
    rows = []
    for rva in pe.relocations:
        section = next(s for s in pe.sections
            if s['rva'] <= rva and rva+8 <= s['rva']+s['size'])
        value = struct.unpack('<Q', pe.read(rva, 8))[0]
        rows.append(dict(rva=rva, before64=value, permissions=section['permissions'],
            inHeaders=section['rva']==0,
            pointsIntoPreferredImage=pe.base <= value < pe.base+len(pe.image),
            directoryAliases=[i for i, (first, size) in pe.directories.items()
                if rva < first+size and first < rva+8]))
    return dict(relocationCount=len(rows), cells=rows,
        executableSiteCount=sum(bool(r['permissions'] & 4) for r in rows),
        headerSiteCount=sum(r['inHeaders'] for r in rows),
        relocationDirectorySHA256=hashlib.sha256(pe.read(*directory)).hexdigest() if directory else None,
        relocatedImageProduced=False, runtimeMappingQualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qualification', type=Path, required=True)
    parser.add_argument('--v2-qualification', type=Path)
    parser.add_argument('--xfg-qualification', type=Path)
    parser.add_argument('--placement-qualification', type=Path)
    parser.add_argument('--current-telegram-receipt', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.parent != BASE or out.exists():
        raise ValueError('Fresh private intake report directory required')
    qualification = args.qualification.resolve()
    qualification.relative_to(BASE)
    q = json.loads(qualification.read_bytes())
    if q['status'] != 'OWNED_DELAY_IMPORT_METADATA_DEFAULTS_BOUNDS_AND_BYTE_PRESERVATION_CHECKED_NOT_RUNTIME_LOADING':
        raise ValueError('Owned metadata qualification required')
    for name, digest in q['sourceSHA256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Qualified metadata source changed: ' + name)
    v2 = None
    if args.v2_qualification:
        v2_path = args.v2_qualification.resolve()
        v2_path.relative_to(BASE)
        v2 = json.loads(v2_path.read_bytes())
        if v2['status'] != 'OWNED_V2_UNWIND_METADATA_DEFAULTS_BOUNDS_AND_BYTE_PRESERVATION_CHECKED_NOT_EXCEPTION_DISPATCH':
            raise ValueError('Owned version2 metadata qualification required')
        for name, digest in v2['sourceSHA256'].items():
            if sha(ROOT/name) != digest:
                raise ValueError('Qualified version2 source changed: ' + name)
    extra_sources = {}
    qualifications = {}
    for option, expected in ((args.xfg_qualification,
            'OWNED_DISABLED_XFG_FALLBACK_METADATA_PRESERVED_NOT_XFG_SECURITY_OR_EXECUTION'),
            (args.placement_qualification,
            'OFFLINE_DATA_RELOCATED_DLLS_REAL_INITIALIZATION_CALLS_AND_REJECTIONS_VERIFIED_NOT_GTA')):
        if option is None:
            continue
        path = option.resolve(); path.relative_to(BASE)
        record = json.loads(path.read_bytes())
        if record['status'] != expected:
            raise ValueError('Successful bounded qualification required: '+expected)
        for name, digest in record['sourceSHA256'].items():
            if sha(ROOT/name) != digest:
                raise ValueError('Qualified source changed: '+name)
        extra_sources.update(record['sourceSHA256'])
        qualifications[str(path.relative_to(ROOT))] = sha(path)
    local = BASE / 'middleware-phone-local-v1'
    dependencies = BASE / 'middleware-dependencies-phone-v1'
    inputs = {}
    for parent, expected in ((local, {'GTA5.exe', 'bink2w64.dll'}),
                             (dependencies, {'launc.dll', 'asiloader.dll'})):
        record = json.loads((parent / 'receipt.json').read_bytes())
        if {item['path'] for item in record['files']} != expected or not record['phoneUsed'] or record['liveTelegram']:
            raise ValueError('Unexpected phone-local input set')
        for item in record['files']:
            path = parent / 'Source' / item['path']
            if path.stat().st_size != item['bytes'] or sha(path) != item['sha256']:
                raise ValueError('Recovered phone input changed')
            inputs[item['path']] = path
    if sha(inputs['GTA5.exe']) != 'e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7':
        raise ValueError('Caller differs from latest original observation')
    telegram = None
    if args.current_telegram_receipt:
        current = args.current_telegram_receipt.resolve()
        current.relative_to(BASE)
        telegram = json.loads(current.read_bytes())
        if (telegram['status'] != 'CURRENT_TELEGRAM_GTA_MIDDLEWARE_RECOVERED_AND_BOUND_FOR_MAC_PREPARATION_NOT_GAMEPLAY'
            or not telegram['liveTelegram'] or not telegram['phoneUsed'] or telegram['gameExecuted']):
            raise ValueError('Successful read-only current Telegram middleware intake required')
        rows = telegram['files']
        if len(rows) != 1 or rows[0]['path'] != 'bink2w64.dll':
            raise ValueError('Single selected current Telegram Bink input required')
        cloud = current.parent/'Source/bink2w64.dll'
        if (sha(cloud) != rows[0]['sha256'] or sha(cloud) != sha(inputs['bink2w64.dll'])
            or cloud.stat().st_size != rows[0]['bytes']):
            raise ValueError('Current Telegram middleware identity mismatch')
    out.mkdir(mode=0o700)
    source_names = ['Scripts/inspect_jsnow_phone_middleware.py',
        'jsnow/Windows/PreparedPE.c', 'jsnow/Windows/PreparedImageNamespace.inc']
    sources = {**q['sourceSHA256'], **(v2['sourceSHA256'] if v2 else {}), **extra_sources,
        **{n: sha(ROOT/n) for n in source_names}}
    proof = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256=sources, qualificationSHA256=sha(qualification),
        inputReceiptSHA256={str(p.relative_to(ROOT)): sha(p) for p in
            (local/'receipt.json', dependencies/'receipt.json')},
        inputSHA256={n: sha(p) for n, p in inputs.items()},
        libraries=[], codeExecuted=False, phoneUsed=False, liveTelegram=False,
        inputProvenance='Previously recovered current phone-local bytes, not fresh Telegram identity or publisher authenticity',
        originalsModified=False, gameplayQualified=False, exceptionDispatchImplemented=False,
        runtimeDelayLoadingImplemented=False)
    if v2:
        proof['v2QualificationSHA256'] = sha(v2_path)
    proof['additionalQualificationSHA256'] = qualifications
    if telegram:
        proof.update(currentTelegramReceiptSHA256=sha(current),
            currentTelegramBinkIdentityMatches=True,
            currentTelegramCallerIdentityRechecked=False)
    try:
        for name in ('bink2w64.dll', 'launc.dll', 'asiloader.dll'):
            raw = inputs[name].read_bytes()
            nt = struct.unpack_from('<I', raw, 0x3c)[0]
            base = struct.unpack_from('<Q', raw, nt+24+24)[0]
            row = dict(path=name, inputSHA256=sha(inputs[name]), inputBytes=len(raw),
                preferredBase=base, metadataParsed=False)
            proof['libraries'].append(row)
            # Keep an explicitly incomplete object only for validated-prefix
            # diagnostics. It is never passed to prepare, linking or execution.
            pe = PE.__new__(PE)
            try:
                pe.__init__(raw, backend_imports=True, allow_exports=True,
                    preserve_delay_import_metadata=True, preserve_chained_unwind_metadata=True,
                    preserve_v2_unwind_metadata=bool(v2),
                    preserve_xfg_fallback_metadata=bool(args.xfg_qualification))
            except ValueError as error:
                row['nextMetadataBoundary'] = str(error)
                if hasattr(pe, 'resources') and hasattr(pe, 'v2_unwind_metadata'):
                    row['validatedPrefixOnly'] = True
                    row['placementInventory'] = relocation_inventory(pe)
                    row['v2UnwindMetadata'] = pe.v2_unwind_metadata
                continue
            row.update(metadataParsed=True, entryRVA=pe.entry, imageBytes=len(pe.image),
                staticImportCount=len(pe.imports), staticImports=pe.imports,
                delayImports=pe.delay_imports, delayProtectedRanges=pe.delay_import_data_ranges,
                unwindMetadata=pe.unwind_metadata, v2UnwindMetadata=pe.v2_unwind_metadata,
                placementInventory=relocation_inventory(pe), exports=pe.exports,
                loadConfiguration=pe.load_configuration,
                internalExportNameMatchesRequestedName=pe.exports['module'].lower()==name)
            if args.placement_qualification and name in ('launc.dll', 'asiloader.dll'):
                base = 0x190000000 if name == 'launc.dll' else 0x1a0000000
                view, metadata = relocated_preparation_view(pe, base)
                row['offlinePlacementPlan'] = metadata
                row['relocatedMetadataReparsed'] = dict(entryVA=view.base+view.entry,
                    staticImportsUnchanged=view.imports==pe.imports,
                    exportRVAsUnchanged=view.exports==pe.exports,
                    loadConfiguration=view.load_configuration,
                    originalFileUnchanged=view.raw==raw,
                    originalPreferredHeaderUnchanged=view.image[:pe.sections[0]['size']]==pe.image[:pe.sections[0]['size']],
                    codeExecuted=False, runtimeMappingQualified=False)
        bases = [r['preferredBase'] for r in proof['libraries']]
        proof['suppliedLibrariesHavePreferredBaseCollision'] = len(set(bases)) != len(bases)
        if not proof['libraries'][0]['metadataParsed']:
            proof['status'] = 'CURRENT_PHONE_BINK_NEXT_METADATA_BOUNDARY_IDENTIFIED_NOT_EXECUTED'
        else:
            proof['status'] = 'CURRENT_PHONE_BINK_METADATA_PRESERVED_NOT_PREPARED_LINKED_OR_EXECUTED'
        if args.placement_qualification and all(r['metadataParsed'] for r in proof['libraries']):
            proof['status'] = 'CURRENT_PHONE_AUXILIARY_METADATA_AND_OFFLINE_PLACEMENT_PLANS_CHECKED_NOT_ORIGINAL_DLL_EXECUTION'
        if any(sha(p) != proof['inputSHA256'][n] for n, p in inputs.items()):
            raise ValueError('Original input changed during inspection')
        if any(sha(ROOT/n) != h for n, h in sources.items()):
            raise ValueError('Source changed during inspection')
    except BaseException as error:
        proof['status'] = 'INCOMPLETE'
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        proof['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(proof, indent=2)+'\n')
    print(json.dumps({'status': proof['status'], 'libraries': [
        {k: r[k] for k in ('path', 'metadataParsed', 'nextMetadataBoundary') if k in r}
        for r in proof['libraries']]}))


if __name__ == '__main__':
    main()
