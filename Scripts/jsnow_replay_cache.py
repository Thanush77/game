"""Bound build-only metadata and object reuse to the immediate preparation.

No game execution, guest-state changes, compiler calls or object-hash exemptions.
The replay driver must still verify every reused object and frozen runtime input.
"""
import hashlib
import json
import re
from pathlib import Path

KEYS=('imageBytes','inputSHA256','decoderSHA256','sourceSHA256',
      'preparedInstructionGuardVersion','binaryAssets','translationUnits')


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def read_bound(path,expected):
    data=Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest()!=expected:
        raise ValueError('bound file SHA mismatch: '+str(path))
    return json.loads(data)


def build_manifest(path,expected):
    full=read_bound(path,expected)
    result={key:full[key]for key in KEYS}
    units=result['translationUnits']
    if not isinstance(units,dict) or not units:
        raise ValueError('translation units required')
    for name,value in units.items():
        if not re.fullmatch(r'Prepared(?:Entry|Program|Group-[0-9]+)\.c|PreparedImage\.S',name):
            raise ValueError('unexpected translation unit name')
        if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{64}',value):
            raise ValueError('invalid translation unit SHA')
    assets=result['binaryAssets']
    if not isinstance(assets,dict) or set(assets)!={'PreparedOriginal.bin','PreparedImage.bin'}:
        raise ValueError('expected original and mapped image assets')
    if any(not isinstance(value,str) or not re.fullmatch('[0-9a-f]{64}',value)
           for value in assets.values()):
        raise ValueError('invalid binary asset SHA')
    return result


def object_cache(before,parent,flags):
    """Check concrete owners, link inputs, source bytes and compile arguments.

    Historical receipts do not record compiler binary hashes. This qualifies
    this retained command-compatible cache, not arbitrary toolchain upgrades.
    """
    link=[command for command in before['commands'] if '-o' in command and
          Path(command[command.index('-o')+1]).name=='owned-startup']
    if len(link)!=1:
        raise ValueError('one parent link command required')
    def split_includes(arguments):
        stripped=[];includes=[];index=0
        while index<len(arguments):
            arg=str(arguments[index])
            if arg=='-I':
                if index+1>=len(arguments):raise ValueError('missing include directory')
                includes.append(Path(arguments[index+1]));index+=2
            else:
                stripped.append(arg);index+=1
        return stripped,includes
    standard=['-std=c11','-O3','-flto=thin','-Wall','-Wextra','-Werror']
    requested,reference_includes=split_includes(flags)
    if requested!=standard or len(reference_includes)!=2:
        raise ValueError('requested compile command options changed')
    cache={}
    owners={}
    checked_headers=set()
    def verify_headers(source,includes):
        pending=[source]
        while pending:
            candidate=pending.pop()
            for name in re.findall(r'^#include "([^"\n]+)"',candidate.read_text(),re.M):
                actual=next((folder/name for folder in [candidate.parent,*includes]
                             if (folder/name).is_file()),None)
                expected=next((folder/name for folder in reference_includes
                               if (folder/name).is_file()),None)
                if actual is None or expected is None or digest(actual)!=digest(expected):
                    raise ValueError('cached include environment changed: '+name)
                if actual not in checked_headers:
                    checked_headers.add(actual);pending.append(actual)
    for category in ('builtTranslationObjectsSHA256','reusedTranslationObjectsSHA256'):
        for name,expected in before[category].items():
            path=Path(name)
            if path.suffix!='.o' or path.stem in cache:
                raise ValueError('duplicate or invalid cached object owner')
            if link[0].count(str(path))!=1:
                raise ValueError('cached object absent or repeated in parent link')
            if digest(path)!=expected:
                raise ValueError('cached object bytes mismatch')
            receipt_path=path.parent/'receipt.json'
            if receipt_path not in owners:
                owners[receipt_path]=read_bound_owner(receipt_path)
            owner=owners[receipt_path]
            recorded=owner['artifactSHA256'].get(path.name,
                owner['builtTranslationObjectsSHA256'].get(str(path)))
            if recorded!=expected:
                raise ValueError('cached object disagrees with owner artifact')
            commands=[command for command in owner['commands'] if '-o' in command and
                      command[command.index('-o')+1]==str(path)]
            if len(commands)!=1 or commands[0].count('-c')!=1:
                raise ValueError('one cached object compile command required')
            command=commands[0]
            source=Path(command[command.index('-c')+1])
            if source.stem!=path.stem or digest(source)!=parent['translationUnits'].get(source.name):
                raise ValueError('cached source differs from parent unit')
            if source.name=='PreparedImage.S':
                expected_command=['xcrun','clang','-Wa,-I'+str(source.parent),
                                  '-c',str(source),'-o',str(path)]
                if any(digest(source.parent/name)!=sha for name,sha in parent['binaryAssets'].items()):
                    raise ValueError('cached assembly binary assets changed')
            else:
                stripped,includes=split_includes(command)
                # Retained groups were built with and without ThinLTO. Both
                # are permitted optimization modes under the same O3/C ABI;
                # flags affecting language, target or numerical semantics are
                # not accepted. Every resolved quoted header must match the
                # frozen reference bytes, regardless of historical directory.
                stripped=[arg for arg in stripped if arg!='-flto=thin']
                expected_command=['xcrun','clang',*[arg for arg in standard if arg!='-flto=thin'],
                                  '-Djn_prepared_budget=jn_startup_observed_budget',
                                  '-c',str(source),'-o',str(path)]
                verify_headers(source,includes)
                command=stripped
            if command!=expected_command:
                raise ValueError('cached compile command options changed: '+str(path)+
                                 '\nactual='+repr(command)+'\nexpected='+repr(expected_command))
            cache[path.stem]=(path,expected)
    return cache


def read_bound_owner(path):
    # These receipts locate a source/command; no object is trusted through the
    # receipt alone. The sealed immediate parent binds the actual object digest.
    full=json.loads(Path(path).read_bytes())
    return {'commands':full['commands'],
            'artifactSHA256':full.get('artifactSHA256',full.get('artifactsSHA256',{})),
            'builtTranslationObjectsSHA256':full.get('builtTranslationObjectsSHA256',{})}


def parent_manifest(folder,before,recipe,current):
    folder=Path(folder)
    expected=before['preparedReceiptSHA256']
    if recipe['previousPreparationReceiptSHA256']!=expected:
        raise ValueError('replay and recipe disagree about immediate parent')
    receipt=read_bound(folder/'receipt.json',expected)
    if receipt['manifestSHA256']!=before['manifestSHA256']:
        raise ValueError('parent receipt and replay manifest disagree')
    result=build_manifest(folder/'prepared/manifest.json',before['manifestSHA256'])
    for key in KEYS[:-1]:
        if result[key]!=current[key]:
            raise ValueError('translation environment or image changed: '+key)
    return result


def same_unit(name,current,parent):
    return (name in current['translationUnits'] and
            current['translationUnits'][name]==parent['translationUnits'].get(name))
