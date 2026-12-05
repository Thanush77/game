#!/usr/bin/env python3
"""Own the exact-baseline cache contract and shallow rejection controls, data only."""
import argparse
import json
from pathlib import Path
import time

import check_jsnow_constructor_batch_model as core
import jsnow_sealed_baseline_validation as cache

ROOT, BASE = core.ROOT, core.BASE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    for protected in (cache.BASELINE, cache.PARENT, cache.CANDIDATE, cache.RUNTIME):
        assert out != protected and protected not in out.parents
    assert not out.exists(), 'Fresh output required; preserve all earlier evidence'
    out.mkdir()
    report = dict(schema='jsnow.sealed-baseline-cache-qualification/1', status='INCOMPLETE',
        sourceSHA256={name: core.sha(ROOT / name) for name in cache.SOURCE_NAMES},
        inputSHA256={}, ownedChecks=[], rootValidation={}, recomputedAPIComparison=False,
        newRunEvidenceValidated=False, fullNewRunAPIComparisonRequired=True,
        fullNewRunSnapshotComparisonRequired=True, guestExecuted=False, gameExecuted=False,
        compilerInvoked=False, phoneUsed=False, networkUsed=False,
        frozenSourcesOrEvidenceModified=False, performanceImprovementMeasured=False)
    try:
        for name in cache.SOURCE_NAMES:
            target = out / 'sources' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
            assert core.sha(target) == report['sourceSHA256'][name]
        started = time.monotonic()
        view = cache._load()
        report['rootValidation'] = cache._validate(view)
        report['rootIntakeAndValidationSeconds'] = time.monotonic() - started
        bindings = cache._bindings(view)
        report['inputSHA256'] = {str(path.relative_to(ROOT)): expected for path, expected in bindings.items()}
        # The real-file positive validation above checks these digests once.
        # Owned controls use that immutable table, avoiding repeated large-file
        # I/O and avoiding a full 35K-record deepcopy for every mutation.
        def owned_digest(path):
            return bindings[Path(path).resolve()]

        canonical = core.digest(core.encoded(view['raw']))
        def check(label, changed, digest=owned_digest, rejected=True):
            try:
                result = cache._validate(changed, digest)
            except (ValueError, KeyError, TypeError, OSError) as error:
                assert rejected, (label, str(error))
                report['ownedChecks'].append(dict(label=label, rejected=True, reason=type(error).__name__ + ': ' + str(error)))
            else:
                assert not rejected, label
                assert result == report['rootValidation']
                report['ownedChecks'].append(dict(label=label, rejected=False))

        def record(name, **fields):
            changed = dict(view, records=dict(view['records']))
            changed['records'][name] = dict(view['records'][name], **fields)
            return changed

        def mapping(name, field, key, value):
            values = dict(view['records'][name][field]); values[key] = value
            return record(name, **{field: values})

        check('exact-owned-view', view, rejected=False)
        raw = dict(view['raw'], apiTrace=list(view['raw']['apiTrace']))
        call = dict(raw['apiTrace'][-1], arguments=list(raw['apiTrace'][-1]['arguments']))
        raw['apiTrace'][-1] = call; call['arguments'][0] = '0x0'
        check('changed-baseline-API-argument', dict(view, raw=raw))
        check('changed-baseline-raw-field', dict(view, raw=dict(view['raw'], nativeInstructions=0)))
        check('wrong-record-count', dict(view, raw=dict(view['raw'], apiTrace=view['raw']['apiTrace'][:-1])))
        check('truncated-baseline', dict(view, raw=dict(view['raw'], apiTraceTruncated=True)))
        check('wrong-canonical-hash', record('tail', rawCanonicalSHA256='0' * 64))
        no_newline = json.dumps(view['raw'], sort_keys=True, separators=(',', ':')).encode()
        check('canonical-trailing-newline-required', record('tail', rawCanonicalSHA256=core.digest(no_newline)))
        check('wrong-embedded-result-hash', dict(view, embeddedCanonicalSHA256='0' * 64))
        check('wrong-baseline-source-receipt', record('tail', captureReceiptSHA256='0' * 64))
        check('wrong-preparation-source-receipt', record('tail', preparationReceiptSHA256='0' * 64))
        first_source = next(iter(view['records']['tail']['sourceSHA256']))
        check('changed-validation-source-digest', mapping('tail', 'sourceSHA256', first_source, '0' * 64))
        first_input = next(iter(view['records']['tail']['inputSHA256']))
        check('changed-sealed-input-digest', mapping('tail', 'inputSHA256', first_input, '0' * 64))
        check('wrong-old-manifest', record('parent', manifestSHA256='0' * 64))
        check('wrong-new-manifest', record('candidate', manifestSHA256='0' * 64))
        check('wrong-old-body-audit-edge', mapping('body', 'evidenceSHA256',
            str((cache.PARENT / 'prepared/manifest.json').relative_to(ROOT)), '0' * 64))
        check('wrong-new-body-audit-edge', mapping('body', 'evidenceSHA256',
            str((cache.CANDIDATE / 'prepared/manifest.json').relative_to(ROOT)), '0' * 64))
        check('missing-retained-prefix-proof', record('tail', prior35420RecordsCompared={}))
        check('wrong-tail-extent', record('tail', retainedPrefixRecords=35451))
        check('wrong-tail-self-comparison', record('tail', isolatedSelfComparison={}))
        check('wrong-body-audit-status', record('body', status='INCOMPLETE'))
        check('supported-bodies-not-audited', record('body', priorSupportedOperationSemanticsUnchanged=False))
        changed = dict(view, new=dict(view['new'], imports=dict(view['new']['imports'])))
        slot = next(iter(changed['new']['imports']))
        changed['new']['imports'][slot] = dict(changed['new']['imports'][slot], name='UnqualifiedAPI')
        check('changed-import', changed)
        changed = dict(view, new=dict(view['new'], imports=dict(view['new']['imports'])))
        changed['new']['imports'].pop(slot)
        check('missing-import', changed)
        site = next(iter(view['new']['operations']))
        changed = dict(view, new=dict(view['new'], operations=dict(view['new']['operations'])))
        changed['new']['operations'][site] = dict(changed['new']['operations'][site], guardExpectedBytes='00')
        check('changed-dispatch-operation', changed)
        changed = dict(view, new=dict(view['new'], operations=dict(view['new']['operations'])))
        changed['new']['operations'].pop(site)
        check('missing-dispatch-site', changed)
        for field in ('instructionEmittersChanged', 'emitterScopesChanged', 'runtimeChanged', 'entryRootsChanged', 'executionBoundsChanged'):
            check('changed-candidate-' + field, record('candidate', **{field: True}))
        check('changed-runtime-root', record('baseline', actualCompiledSourceRoot=str(cache.PARENT)))
        runtime_map = dict(view['records']['baseline']['compiledRuntimeSourceSHA256'])
        runtime_map[next(iter(runtime_map))] = '0' * 64
        check('changed-runtime-source', record('baseline', compiledRuntimeSourceSHA256=runtime_map))
        for name in cache.EXTENSIONS:
            changed = dict(view, new=dict(view['new']))
            changed['new'][name] = dict(view['new'][name], qualificationSHA256='0' * 64)
            check('changed-scope-' + name, changed)
        check('body-runtime-change', record('body', runtimeChanged=True))
        check('body-scope-count', record('body', inheritedExtensionCount=6))
        def missing(path):
            if Path(path).resolve() == cache.TAIL:
                raise FileNotFoundError('owned missing sealed audit')
            return owned_digest(path)
        def unreadable(path):
            if Path(path).resolve() == cache.RUNTIME / 'jsnow/Windows/PreparedWin32.c':
                raise PermissionError('owned unreadable runtime source')
            return owned_digest(path)
        check('missing-file-rejects', view, missing)
        check('file-read-error-rejects', view, unreadable)
        assert core.digest(core.encoded(view['raw'])) == canonical
        assert cache._bindings(view) == bindings
        assert report['sourceSHA256'] == view['sources']
        assert all(core.sha(ROOT / name) == expected for name, expected in report['sourceSHA256'].items())
        report.update(status=cache.QUALIFICATION_STATUS, ownedControlCount=len(report['ownedChecks']),
            ownedRejectedControls=sum(row['rejected'] for row in report['ownedChecks']),
            shallowMutationControls=True, rawAndSealedViewsUnchanged=True,
            publicReuseSourceBound=True, publicReuseExecuted=False)
        # Qualify the actual public entry too. This small owned proof contains
        # bindings/results, not another copy of the 35K-record observation.
        public_proof = dict(report, artifactSHA256={str(path.relative_to(out)): core.sha(path)
            for path in (out / 'sources').rglob('*') if path.is_file()})
        public_path = out / 'owned-public-qualification.json'
        public_path.write_text(json.dumps(public_proof, indent=2) + '\n')
        started = time.monotonic()
        assert cache.reuse(public_path, view['raw']) == report['rootValidation']
        report['publicReuseElapsedSeconds'] = time.monotonic() - started
        report['publicReuseExecuted'] = True
        public_rejections = []
        bad_source = dict(public_proof['sourceSHA256'])
        bad_source[cache.SOURCE_NAMES[0]] = '0' * 64
        bad_input = dict(public_proof['inputSHA256'])
        bad_input[next(iter(bad_input))] = '0' * 64
        bad_inputs = {str((out / 'owned-missing-file').relative_to(ROOT)): '0' * 64,
            **public_proof['inputSHA256']}
        for label, bad in (
            ('public-incomplete-proof', dict(public_proof, status='INCOMPLETE')),
            ('public-source-digest', dict(public_proof, sourceSHA256=bad_source)),
            ('public-input-digest', dict(public_proof, inputSHA256=bad_input)),
            ('public-missing-input', dict(public_proof, inputSHA256=bad_inputs)),
            ('public-new-run-claim', dict(public_proof, newRunEvidenceValidated=True))):
            path = out / (label + '.json')
            path.write_text(json.dumps(bad, indent=2) + '\n')
            try:
                cache.reuse(path, view['raw'])
            except (ValueError, KeyError, TypeError, OSError):
                public_rejections.append(label)
            else:
                raise AssertionError('corrupt public proof accepted:' + label)
        try:
            cache.reuse(out / 'owned-missing-qualification.json', view['raw'])
        except (ValueError, KeyError, TypeError, OSError):
            public_rejections.append('public-missing-qualification')
        else:
            raise AssertionError('missing public proof accepted')
        report['publicProofRejections'] = public_rejections
        report['publicRejectedControlCount'] = len(public_rejections)
        assert len(public_rejections) == 6
        assert core.digest(core.encoded(view['raw'])) == canonical
        assert all(core.sha(ROOT / name) == expected for name, expected in report['sourceSHA256'].items())
    except BaseException as error:
        report['status'] = 'INCOMPLETE'
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['artifactSHA256'] = {str(path.relative_to(out)): core.sha(path) for path in out.rglob('*')
            if path.is_file() and path.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('status', 'ownedControlCount', 'ownedRejectedControls',
        'rootIntakeAndValidationSeconds')}))


if __name__ == '__main__':
    main()
