#!/usr/bin/env python3
"""Qualify replay object reuse against real preparation ancestry and reverts.

This is a Python-only build policy check. It neither compiles nor runs a game.
Original preparation receipts, game bytes and generated sources are read-only.
"""
import argparse
import copy
from datetime import datetime, timezone
import json
from pathlib import Path

from jsnow_replay_cache import KEYS, build_manifest, digest, parent_manifest, same_unit, object_cache

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def read(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    out.mkdir(exist_ok=False)
    names = ['Scripts/check_jsnow_replay_cache.py', 'Scripts/jsnow_replay_cache.py',
             'Scripts/replay_jsnow_leap_year_v2.py']
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
                  sourceSHA256={n: digest(ROOT / n) for n in names},
                  phoneUsed=False, compilerUsed=False, gameExecuted=False,
                  gameplayQualified=False, rejectedControls=[])
    for name in names:
        dest = out / 'sources' / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((ROOT / name).read_bytes())

    def reject(name, operation):
        try:
            operation()
        except ValueError as error:
            report['rejectedControls'].append(dict(name=name, error=str(error)))
        else:
            raise AssertionError('accepted invalid cache control: ' + name)

    try:
        prior = read(BASE / 'gta-hash-lookup-startup-v1/receipt.json')
        recipe = read(BASE / 'gta-leap-year-code-v1/receipt.json')
        current_path = BASE / 'gta-leap-year-code-v1/prepared/manifest.json'
        current = build_manifest(current_path, recipe['manifestSHA256'])
        folder = BASE / 'gta-hash-lookup-code-v2'
        parent = parent_manifest(folder, prior, recipe, current)
        assert set(current) == set(parent) == set(KEYS)
        assert 'operations' not in current and 'imports' not in current
        build = BASE / 'gta-object-reset-startup-v1'
        flags = ['-std=c11', '-O3', '-flto=thin', '-Wall', '-Wextra', '-Werror',
                 '-I', build/'sources/jsnow/Windows', '-I', build/'sources/Tests']
        cache = object_cache(prior, parent, flags)
        rebuild = sorted(name for name in current['translationUnits']
                         if Path(name).stem not in cache or not same_unit(name, current, parent))
        assert rebuild == ['PreparedEntry.c', 'PreparedGroup-289.c', 'PreparedGroup-40.c'], rebuild
        # Verify current bytes, not only manifest equality. This is also what
        # the driver does for every input source and reused object.
        for name, sha in current['translationUnits'].items():
            assert digest(current_path.parent / name) == sha, name
        reused = 0
        for name in current['translationUnits']:
            if name in rebuild:
                continue
            path, sha = cache[Path(name).stem]
            assert digest(path) == sha, str(path)
            reused += 1
        old_path = BASE / 'gta-hash-insert-code-v3/prepared/manifest.json'
        old = build_manifest(old_path, digest(old_path))
        stale_rebuild = sorted(name for name in current['translationUnits']
                               if Path(name).stem not in cache or not same_unit(name, current, old))
        assert set(stale_rebuild) - set(rebuild) == {
            'PreparedGroup-54.c', 'PreparedGroup-55.c',
            'PreparedGroup-287.c', 'PreparedGroup-288.c'}
        # Real source-revert regression: reverting a current unit to an older
        # source must not reuse an object compiled from the immediate parent's
        # different source. The former distant-baseline policy accepts it.
        reverted = copy.deepcopy(current)
        name = 'PreparedGroup-54.c'
        assert old['translationUnits'][name] != parent['translationUnits'][name]
        reverted['translationUnits'][name] = old['translationUnits'][name]
        assert same_unit(name, reverted, old)
        assert not same_unit(name, reverted, parent)
        assert not same_unit('PreparedGroup-999999.c', current, parent)
        report['cachedObjectCommandsAndOwnersChecked'] = len(cache)
        report['historicalCompilerBinaryIdentityKnown'] = False
        reject('compiler option change', lambda: object_cache(prior, parent, [
            '-O2' if value == '-O3' else value for value in flags]))
        wrong_owner = copy.deepcopy(prior)
        path, sha = next(iter(prior['builtTranslationObjectsSHA256'].items()))
        wrong_owner['reusedTranslationObjectsSHA256'][path] = sha
        reject('duplicate object owners', lambda: object_cache(wrong_owner, parent, flags))
        wrong_link = copy.deepcopy(prior)
        for command in wrong_link['commands']:
            if '-o' in command and Path(command[command.index('-o')+1]).name=='owned-startup':
                command.remove(path)
        reject('object absent from actual parent link', lambda: object_cache(wrong_link, parent, flags))
        report['actualAncestry'] = dict(
            currentPreparationReceiptSHA256=digest(BASE / 'gta-leap-year-code-v1/receipt.json'),
            previousStartupReceiptSHA256=digest(BASE / 'gta-hash-lookup-startup-v1/receipt.json'),
            parentPreparationReceiptSHA256=digest(folder / 'receipt.json'),
            currentManifestSHA256=digest(current_path), parentManifestSHA256=prior['manifestSHA256'],
            distantBaselineManifestSHA256=digest(old_path), requiredRebuild=rebuild,
            distantBaselineRebuild=stale_rebuild, verifiedReusableObjects=reused,
            revertedUnit=name, stalePolicyIncorrectlyAcceptsRevert=True,
            immediateParentPolicyRejectsRevert=True)
        bad_recipe = dict(recipe, previousPreparationReceiptSHA256='0' * 64)
        reject('recipe parent mismatch', lambda: parent_manifest(folder, prior, bad_recipe, current))
        bad_prior = dict(prior, preparedReceiptSHA256='0' * 64)
        matched_bad_recipe = dict(recipe, previousPreparationReceiptSHA256='0' * 64)
        reject('bound parent receipt bytes', lambda: parent_manifest(folder, bad_prior, matched_bad_recipe, current))
        bad_prior = dict(prior, manifestSHA256='0' * 64)
        reject('parent receipt manifest mismatch', lambda: parent_manifest(folder, bad_prior, recipe, current))
        reject('current manifest bytes mismatch', lambda: build_manifest(current_path, '0' * 64))
        for key in KEYS[:-1]:
            changed = dict(current)
            changed[key] = {'changed': True}
            reject('changed environment ' + key,
                   lambda changed=changed: parent_manifest(folder, prior, recipe, changed))
        # Small owned files exercise malformed manifests without changing any
        # real preparation or producing copies of large private game metadata.
        owned = out / 'owned'
        owned.mkdir()
        header = build/'sources/jsnow/Windows/PreparedPE.h'
        (owned/'PreparedPE.h').write_bytes(header.read_bytes()+b'\n/* changed cached header */\n')
        changed_headers = [*flags[:-4], '-I', owned, '-I', build/'sources/Tests']
        reject('changed resolved header bytes', lambda: object_cache(prior, parent, changed_headers))
        miniature = {key: current[key] for key in KEYS[:-1]}
        miniature['translationUnits'] = {'PreparedEntry.c': 'a' * 64}
        def check_owned(value):
            path = owned / 'candidate.json'
            path.write_text(json.dumps(value))
            return build_manifest(path, digest(path))
        assert check_owned(miniature) == miniature
        for label, units in [
            ('empty units', {}), ('nonmapping units', []),
            ('path traversal', {'../PreparedEntry.c': 'a' * 64}),
            ('arbitrary file', {'PreparedEntry.o': 'a' * 64}),
            ('invalid hash', {'PreparedEntry.c': 'x' * 64}),
            ('short hash', {'PreparedEntry.c': 'a' * 63}),
            ('nonstring hash', {'PreparedEntry.c': 0})]:
            reject(label, lambda units=units: check_owned(dict(miniature, translationUnits=units)))
        for name, sha in report['sourceSHA256'].items():
            assert digest(ROOT / name) == sha, name
        report['status'] = 'IMMEDIATE_PARENT_SOURCE_REUSE_REVERT_AND_REJECTION_POLICY_QUALIFIED_NOT_GAMEPLAY'
        report['newDriverExecuted'] = False
        report['speedImprovementMeasured'] = False
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(path.relative_to(out)): digest(path)
                                   for path in out.rglob('*')
                                   if path.is_file() and path.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ['status', 'actualAncestry', 'rejectedControls']}))


if __name__ == '__main__':
    main()
