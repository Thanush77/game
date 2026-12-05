#!/usr/bin/env python3
"""Owned, offline DIR64 data-placement checks; no generated/original code runs."""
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
SOURCES = ['Scripts/check_jsnow_data_relocations.py',
    'Scripts/check_jsnow_delay_import_metadata.py', 'Scripts/generate_aot_block_replay.py',
    'jsnow/Windows/PreparedAddressSpace.h',
    *['jsnow/Compiler/'+name for name in ('PreparePE.py', 'PEDataRelocations.py',
        'PEDelayImports.py', 'PEMetadata.py', 'CompileBlocks.py', 'PrepareInstructions.py',
        'PrepareVectorInstructions.py', 'PrepareFloatingInstructions.py', 'PEImageStorage.py',
        'PartitionPrepared.py', 'PreparedUnits.py')]]
STATUS = 'OWNED_OFFLINE_DATA_DIR64_RELOCATIONS_EXACT_AND_REJECTIONS_CHECKED_NOT_RUNTIME_ADMISSION'
PREFERRED = 0x180000000
LOAD = 0x190000000
OPTIONAL = 0x98
RELOC = 0x2600
SITES = (0x2800, 0x2808, 0x2810)
TARGETS = (0x1000, 0x2500, 0)
CONFIG = 0x2a00


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if output.parent != BASE.resolve() or output.exists():
        raise ValueError('Fresh direct child of bounded intake Reports required')
    sources = {name:sha(ROOT/name) for name in SOURCES}
    output.mkdir()
    proof = dict(schema='jsnow.offline-data-dir64-relocation-qualification/1', status='INCOMPLETE',
        sourceSHA256=sources, checks=[], rejectedControls=[], ownedPEOnly=True,
        originalDLLParsed=False, originalDLLExecuted=False, originalGameExecuted=False,
        decoderExecuted=False, compilerExecuted=False, phoneUsed=False, runtimeChanged=False,
        runtimeAdmissionQualified=False, otherImagePlacementsQualified=False,
        exceptionDispatchImplemented=False, gameplayQualified=False)
    try:
        sys.path.insert(0, str(ROOT/'jsnow/Compiler'))
        sys.path.insert(0, str(ROOT/'Scripts'))
        import PreparePE as production
        import PEDataRelocations as relocation
        import check_jsnow_delay_import_metadata as owned

        def check(label, condition):
            if not condition:raise AssertionError(label)
            proof['checks'].append(label)

        def rejects(label, action):
            try:action()
            except (ValueError, UnicodeError, struct.error):proof['rejectedControls'].append(label)
            else:raise AssertionError('Invalid relocation accepted: '+label)

        def put(raw, rva, fmt, *values):
            struct.pack_into(fmt, raw, owned.rva_offset(rva), *values)

        def directory(raw, index, rva, size):
            struct.pack_into('<II', raw, OPTIONAL+112+index*8, rva, size)

        def block(sites):
            result = bytearray()
            pages = sorted({rva & ~4095 for rva in sites})
            for page in pages:
                words = [0xa000+(rva-page) for rva in sites if rva & ~4095 == page]
                if len(words) & 1:words.append(0)
                result.extend(struct.pack('<II', page, 8+2*len(words)))
                result.extend(struct.pack('<'+'H'*len(words), *words))
            return bytes(result)

        def fixture(*, config=False, readonly=False):
            raw = bytearray(owned.owned_pe(delay=False))
            sites = list(SITES)
            for site, target in zip(SITES, TARGETS, strict=True):put(raw, site, '<Q', PREFERRED+target)
            if config:
                directory(raw, 10, CONFIG, 304)
                put(raw, CONFIG, '<I', 304)
                # Cookie storage contains ordinary entropy and is not itself a
                # relocatable image pointer. The cookie VA field is relocated.
                put(raw, CONFIG+88, '<Q', PREFERRED+0x2c00)
                put(raw, 0x2c00, '<Q', 0x2b992ddfa232)
                put(raw, CONFIG+112, '<QQ', PREFERRED+0x2c10, PREFERRED+0x2c18)
                put(raw, CONFIG+144, '<I', 0x100)
                for index, cell in enumerate((0x2c20, 0x2c28, 0x2c30)):
                    put(raw, CONFIG+280+8*index, '<Q', PREFERRED+cell)
                cells = (0x2c10, 0x2c18, 0x2c20, 0x2c28, 0x2c30)
                for index, cell in enumerate(cells):put(raw, cell, '<Q', PREFERRED+(0x1010 if index & 1 else 0x1020))
                sites += [CONFIG+offset for offset in (88,112,120,280,288,296)]+list(cells)
            table = block(sites)
            directory(raw, 5, RELOC, len(table))
            raw[owned.rva_offset(RELOC):owned.rva_offset(RELOC)+len(table)] = table
            if readonly:struct.pack_into('<I', raw, OPTIONAL+240+40+36, 0x40000040)
            return bytes(raw), sorted(sites)

        def parse(raw, **options):
            return production.PE(raw, backend_imports=True, allow_exports=True, **options)

        def state(pe):
            return deepcopy(pe.__dict__)

        def apply(pe, base=LOAD):
            before = state(pe)
            try:return relocation.relocate_data_pointers(pe, base)
            finally:
                if pe.__dict__ != before:raise AssertionError('Relocation mutated input PE')

        def run(raw, **options):
            return apply(parse(bytes(raw), **options))

        def changed_raw(raw, rva, fmt, *values):
            changed = bytearray(raw);put(changed, rva, fmt, *values);return bytes(changed)

        def rebind(raw, model):
            """Coherent original bytes/mapping for malformed-model controls.

            This is never used for an accepted fixture. It reaches the helper's
            checks after mutations the production parser may reject earlier.
            """
            pe = deepcopy(model);pe.raw = bytes(raw)
            image = bytearray(len(pe.image));image[:0x200] = raw[:0x200]
            image[0x1000:0x1200] = raw[0x200:0x400]
            image[0x2000:0x3800] = raw[0x400:0x1c00]
            pe.image = image
            return pe

        raw, sites = fixture();(output/'owned-data-relocations.dll').write_bytes(raw)
        pe = parse(raw);before = state(pe)
        expected_preferred = bytearray(0x4000)
        expected_preferred[:0x200] = raw[:0x200]
        expected_preferred[0x1000:0x1200] = raw[0x200:0x400]
        expected_preferred[0x2000:0x3800] = raw[0x400:]
        check('independent-entire-preferred-mapping',pe.image == expected_preferred)
        positive = []
        for label, load in (('positive',LOAD), ('negative',0x170000000),
                            ('lowest',0x100000000), ('highest-fitting',0xfffffc000)):
            image, metadata = apply(pe, load)
            expected = bytearray(expected_preferred)
            records = []
            for site, target in zip(SITES, TARGETS, strict=True):
                struct.pack_into('<Q', expected, site, load+target)
                records.append(dict(rva=site,before=PREFERRED+target,after=load+target))
            check(label+'-exact-entire-image-and-complete-records', image == expected and metadata['records'] == records)
            check(label+'-preferred-header-and-source-unchanged', image[:0x200] == raw[:0x200] and pe.__dict__ == before and
                struct.unpack_from('<Q',image,OPTIONAL+24)[0] == PREFERRED)
            check(label+'-hashes-and-explicit-placement', metadata['preferredBase'] == PREFERRED and
                metadata['loadBase'] == load and metadata['delta'] == load-PREFERRED and
                metadata['preferredImageSHA256'] == hashlib.sha256(expected_preferred).hexdigest() and
                metadata['relocatedImageSHA256'] == hashlib.sha256(expected).hexdigest() and
                metadata['originalSHA256'] == hashlib.sha256(raw).hexdigest())
            check(label+'-no-execution-or-admission-claim', metadata['originalPEUnchanged'] is True and
                metadata['originalHeaderBytesPreserved'] is True and
                all(metadata[key] is False for key in ('runtimeAdmissionImplemented','codeExecuted','otherImagePlacementsValidated')))
            positive.append(metadata)
        readonly, _ = fixture(readonly=True)
        check('readonly-data-is-supported',run(readonly)[1]['records'] == positive[0]['records'])
        config_raw, config_sites = fixture(config=True)
        (output/'owned-loadconfig-relocations.dll').write_bytes(config_raw)
        config_pe = parse(config_raw,preserve_xfg_fallback_metadata=True)
        config_image, config_metadata = apply(config_pe)
        expected = bytearray(config_pe.image)
        for site in config_sites:struct.pack_into('<Q',expected,site,LOAD+struct.unpack_from('<Q',config_pe.image,site)[0]-PREFERRED)
        check('six-config-fields-and-five-target-cells-exact', config_image == expected and
            [row['rva'] for row in config_metadata['records']] == config_sites and len(config_sites) == 14)
        check('guard-target-cells-outside-config-remain-relocatable',all(
            struct.unpack_from('<Q',config_image,cell)[0] in (LOAD+0x1010,LOAD+0x1020)
            for cell in (0x2c10,0x2c18,0x2c20,0x2c28,0x2c30)))
        check('cookie-entropy-and-all-nonrelocated-bytes-preserved',config_image[0x2c00:0x2c08] == config_pe.image[0x2c00:0x2c08] and
            {i for i,(a,b) in enumerate(zip(config_image,config_pe.image,strict=True)) if a != b} <=
            {site+j for site in config_sites for j in range(8)})
        # Strict placement controls include bools, which are Python integers.
        for base in (None,False,True,1.0,'0x190000000',0,0xffffffff,0x1000000000,
                     LOAD+1,LOAD+4095,PREFERRED,PREFERRED-4096,PREFERRED+4096,
                     0xffffff000,0xffffffff000,0xffffffff00000000):
            rejects('load-base-'+repr(base),lambda base=base:apply(pe,base))
        with patch.object(relocation,'_reserved_ranges',return_value=[('owned-reservation',LOAD,4096)]):
            rejects('owned-runtime-reservation-overlap',lambda:apply(pe))
        for key,value in (('is_dll',False),('backend_imports',False),('large_image',True),('exports',None)):
            damaged=deepcopy(pe);setattr(damaged,key,value)
            rejects('requires-parsed-small-DLL-'+key,lambda damaged=damaged:apply(damaged))
        for base in (0xfffff000,0x1000000000):
            damaged=deepcopy(pe);bad=bytearray(raw);struct.pack_into('<Q',bad,OPTIONAL+24,base)
            damaged=rebind(bad,damaged);damaged.base=base
            rejects('preferred-base-range-'+hex(base),lambda damaged=damaged:apply(damaged))
        for flag in (1,0x2001):
            bad=bytearray(raw);struct.pack_into('<H',bad,0x84+18,flag)
            rejects('RELOCS_STRIPPED-'+hex(flag),lambda bad=bad:run(bad))
        bad=bytearray(raw);directory(bad,5,0,0)
        rejects('missing-relocation-directory',lambda:run(bad))
        for value in (0,PREFERRED-1,PREFERRED+0x4000,0xffffffffffffffff,PREFERRED+0x1800):
            rejects('original-pointer-not-readable-in-image-'+hex(value),lambda value=value:run(changed_raw(raw,SITES[0],'<Q',value)))
        # Table mutations deliberately retain raw/image identity where helper-
        # only DWORD alignment and complete-set checks need to be exercised.
        for label,rva,fmt,values in (
            ('page-alignment',RELOC,'<I',(0x2001,)),
            ('block-short',RELOC+4,'<I',(6,)),
            ('block-odd',RELOC+4,'<I',(15,)),
            ('block-overrun',RELOC+4,'<I',(20,)),
            ('unsupported-kind',RELOC+8,'<H',(0x3800,)),
            ('duplicate-site',RELOC+10,'<H',(0xa800,)),
            ('overlapping-site',RELOC+10,'<H',(0xa804,))):
            bad=changed_raw(raw,rva,fmt,*values)
            rejects('malformed-table-'+label,lambda bad=bad:run(bad))
        for extent in (8,10,14):
            bad=bytearray(raw);put(bad,RELOC,'<II',0x2000,extent);directory(bad,5,RELOC,extent)
            if extent==8:bad[owned.rva_offset(RELOC)+8:owned.rva_offset(RELOC)+16]=bytes(8)
            model=rebind(bad,pe);model.directories[5]=(RELOC,extent)
            model.relocations=[] if extent==8 else [SITES[0]] if extent==10 else list(SITES)
            rejects('helper-empty-or-nonDWORD-block-'+str(extent),lambda model=model:apply(model))
        for changes in ([],list(SITES[:-1]),list(SITES)+[0x2820],list(SITES)+[SITES[0]]):
            damaged=deepcopy(pe);damaged.relocations=changes
            rejects('complete-parsed-list-'+repr(changes),lambda damaged=damaged:apply(damaged))
        damaged=deepcopy(pe);damaged.image[SITES[0]] ^= 1
        rejects('changed-mapped-image',lambda:apply(damaged))
        damaged=deepcopy(pe);damaged.directories[5]=(RELOC,12)
        rejects('changed-parsed-directory',lambda:apply(damaged))
        damaged=deepcopy(pe);damaged.sections[2]['permissions']=1
        rejects('changed-parsed-section',lambda:apply(damaged))
        for label,ranges in (('static-import',[(SITES[0],SITES[0]+8)]),
                             ('crossing-static-import',[(SITES[0]+7,SITES[0]+9)])):
            damaged=deepcopy(pe);damaged.import_data_ranges += ranges
            rejects(label+'-alias',lambda damaged=damaged:apply(damaged))
        damaged=deepcopy(pe);damaged.export_data_ranges.append((SITES[1],SITES[1]+8))
        rejects('export-metadata-alias',lambda:apply(damaged))
        damaged=deepcopy(pe);damaged.imports[SITES[2]]=deepcopy(next(iter(pe.imports.values())))
        rejects('IAT-cell-alias',lambda:apply(damaged))
        # Explicit forbidden TLS/delay state is rejected even before mapping.
        for index in (9,13):
            damaged=deepcopy(pe);damaged.directories[index]=(0x2900,40 if index==9 else 64)
            rejects('static-directory-subset-'+str(index),lambda damaged=damaged:apply(damaged))
        for key,value in (('bytes',1),('zeros',1),('indexRVA',0x2900),('callbacks',[0x1000]),('callbackRVA',0x2910)):
            damaged=deepcopy(pe);damaged.tls[key]=value
            rejects('parsed-TLS-subset-'+key,lambda damaged=damaged:apply(damaged))
        damaged=deepcopy(pe);damaged.delay_imports={'descriptors':[{}]}
        rejects('parsed-delay-subset',lambda:apply(damaged))
        unwind=bytearray(raw);directory(unwind,3,0x2900,12)
        put(unwind,0x2900,'<III',0x1000,0x1001,0x2700)
        # Pointer base+1 also encodes a valid v1, zero-slot unwind header in
        # its first four bytes. Thus this reaches XDATA overlap validation.
        put(unwind,0x2700,'<Q',PREFERRED+1)
        table=block([0x2700]);directory(unwind,5,RELOC,len(table))
        unwind[owned.rva_offset(RELOC):owned.rva_offset(RELOC)+len(table)]=table
        rejects('unwind-record-outside-pdata-directory-alias',lambda:run(unwind))
        # Move an entire relocation set onto a protected location. Mutating both
        # table and model prevents stale-list equality from being the oracle.
        for label,site in (('header',0x100),('RX',0x1080),('IAT',0x20a0),
                           ('IAT-terminator',0x20a8),('export-directory',0x2120),
                           ('unmapped',0x1800),('section-crossing',0x3ffc)):
            bad=bytearray(raw);table=block([site]);directory(bad,5,RELOC,len(table))
            bad[owned.rva_offset(RELOC):owned.rva_offset(RELOC)+len(table)]=table
            model=rebind(bad,pe);model.directories[5]=(RELOC,len(table));model.relocations=[site]
            rejects('site-'+label,lambda model=model:apply(model))
        # A new small RX section shares the site's 4KiB page without overlapping
        # its byte span. Raw/model edits agree, so the page policy is decisive.
        bad=bytearray(raw);disk=len(bad);bad.extend(bytes(0x200));struct.pack_into('<H',bad,0x86,3)
        section=OPTIONAL+240+2*40
        bad[section:section+8]=b'.shared\0'
        struct.pack_into('<IIII',bad,section+8,0x100,0x3f00,0x100,disk)
        struct.pack_into('<I',bad,section+36,0x60000020)
        # The base .data mapping stops at3800, leaving this distinct RX extent.
        struct.pack_into('<I',bad,OPTIONAL+240+40+8,0x1800)
        put(bad,SITES[0],'<Q',PREFERRED+0x1000)
        table=block([0x3700]);put(bad,0x3700,'<Q',PREFERRED+0x1000)
        directory(bad,5,RELOC,len(table));bad[owned.rva_offset(RELOC):owned.rva_offset(RELOC)+len(table)]=table
        rejects('data-site-shares-RX-page',lambda:run(bad))
        for key in ('securityCookie','guardFlags','guardPointers'):
            damaged=deepcopy(config_pe)
            damaged.load_configuration[key] = [] if key=='guardPointers' else 0
            rejects('changed-known-config-'+key,lambda damaged=damaged:apply(damaged))
        damaged=deepcopy(config_pe);damaged.load_configuration['xfgFallbackMetadata']['pointers'][0]['target'] += 16
        rejects('changed-finalized-XFG-target',lambda:apply(damaged))
        damaged=rebind(changed_raw(config_raw,CONFIG+144,'<I',0x800100),config_pe)
        damaged.load_configuration['guardFlags']=0x800100
        rejects('coherent-XFG-enabled-config-is-unsupported',lambda:apply(damaged))
        for offset in (0,80,96,104,128,136,144,152,272,304):
            site=CONFIG+offset;bad=bytearray(config_raw)
            if offset==304:
                directory(bad,10,CONFIG,320);put(bad,CONFIG,'<I',320)
            # Offset0 also destroys its size; both the parser and helper must
            # fail. The others reach exact whitelist/known-field validation.
            put(bad,site,'<Q',PREFERRED+0x2c00)
            updated=sorted(set(config_sites+[site]));table=block(updated)
            directory(bad,5,RELOC,len(table));bad[owned.rva_offset(RELOC):owned.rva_offset(RELOC)+len(table)]=table
            rejects('unsupported-config-VA-offset-'+str(offset),lambda bad=bad:run(bad,preserve_xfg_fallback_metadata=True))
        # Large but bounded owned tables exercise both exact published limits.
        def many_fixture(count, directory_bytes=None):
            result=bytearray(raw[:0x400]);result.extend(bytes(0x18000))
            result[0x400:0x1c00]=raw[0x400:]
            struct.pack_into('<I',result,OPTIONAL+56,0x1a000)
            struct.pack_into('<IIII',result,OPTIONAL+240+40+8,0x18000,0x2000,0x18000,0x400)
            cells=[0x8000+8*index for index in range(count)]
            offset=lambda rva:0x400+rva-0x2000
            for cell in cells:struct.pack_into('<Q',result,offset(cell),PREFERRED+0x1000)
            table=block(cells)
            if directory_bytes is not None:
                # One relocation with ABSOLUTE padding, never invented pointers.
                table=struct.pack('<IIHH',0x8000,directory_bytes,0xa000,0)+bytes(directory_bytes-12)
            directory(result,5,0x3000,len(table));result[offset(0x3000):offset(0x3000)+len(table)]=table
            return bytes(result)
        limit=many_fixture(4096)
        check('4096-record-limit-accepted',len(run(limit)[1]['records'])==4096)
        rejects('4097-record-limit-rejected',lambda:run(many_fixture(4097)))
        # Place the sole site above the full65536B directory extent.
        maximum=bytearray(many_fixture(1,65536))
        struct.pack_into('<I',maximum,0x400+0x3000-0x2000,0x18000)
        struct.pack_into('<Q',maximum,0x400+0x18000-0x2000,PREFERRED+0x1000)
        check('65536-directory-limit-accepted',len(run(maximum)[1]['records'])==1)
        oversized=bytearray(maximum);directory(oversized,5,0x3000,65540)
        struct.pack_into('<I',oversized,0x400+0x3000-0x2000+4,65540)
        rejects('65540-directory-limit-rejected',lambda:run(oversized))
        check('repeat-relocation-returns-independent-copy',apply(pe)[0] is not pe.image and pe.__dict__==before)
        proof['sourceAfterSHA256']={name:sha(ROOT/name) for name in SOURCES}
        check('complete-consumed-source-closure-unchanged',proof['sourceAfterSHA256']==sources)
        for name in SOURCES:
            destination=output/'sources'/name;destination.parent.mkdir(parents=True,exist_ok=True)
            destination.write_bytes((ROOT/name).read_bytes())
        proof.update(status=STATUS,positivePlacements=positive,loadConfigurationPlacement=config_metadata,
            checkCount=len(proof['checks']),rejectedControlCount=len(proof['rejectedControls']),
            maximumRelocations=4096,maximumRelocationDirectoryBytes=65536,
            inputPEUnchangedOnSuccessAndRejection=True,completeImageCompared=True,
            artifactSHA256={str(path.relative_to(output)):sha(path) for path in output.rglob('*') if path.is_file()})
    except BaseException as error:
        proof['status']='INCOMPLETE';proof['failure']=type(error).__name__+': '+str(error)
        raise
    finally:
        (output/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps({key:proof[key] for key in ('status','checkCount','rejectedControlCount')}))


if __name__=='__main__':
    main()
