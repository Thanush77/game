#!/usr/bin/env python3
"""Read-only supplement binding a sealed routing proof to its actual inputs.

No routing/native check is rerun. Corruption controls alter in-memory receipt
copies only; historical scripts, evidence, source files and game bytes stay as-is.
"""
import argparse
import copy
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
STATUS = 'STRUCTURE_AUDIT_SOURCE_AND_EVIDENCE_BINDINGS_CHECKED_NOT_GAMEPLAY'


def receipt_path(path):
    path = path.resolve()
    return path / 'receipt.json' if path.is_dir() else path


def verify_maps(records, paths, actual):
    for key in ('candidate', 'plan', 'audit', 'structure'):
        record, folder = records[key], paths[key].parent
        for field, root in (('sourceSHA256', ROOT), ('artifactSHA256', folder), ('evidenceSHA256', ROOT)):
            for name, digest in record.get(field, {}).items():
                assert actual[(root / name).resolve()] == digest, (key, field, name)


def links(records, paths, actual):
    candidate, plan, audit, structure, parent = [records[name] for name in
                                               ('candidate', 'plan', 'audit', 'structure', 'parent')]
    assert candidate['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert plan['status'] == 'CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED'
    assert audit['status'] == 'BATCH_COVERAGE_PRIOR_SEMANTICS_AND_GUARDED_BYTES_AUDITED_NOT_RUNTIME_QUALIFIED'
    assert structure['status'] == 'BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED'
    assert Path(candidate['planningPath']).resolve() == paths['plan'].parent
    assert Path(candidate['preparationParentPath']).resolve() == Path(plan['planningParentPath']).resolve() == paths['parent'].parent
    assert candidate['planningReceiptSHA256'] == actual[paths['plan']]
    assert candidate['previousPreparationReceiptSHA256'] == plan['previousPreparationReceiptSHA256'] == actual[paths['parent']]
    assert candidate['manifestSHA256'] == actual[paths['candidateManifest']]
    assert plan['manifestSHA256'] == parent['manifestSHA256'] == actual[paths['parentManifest']]
    assert candidate['captureReceiptSHA256'] == plan['captureReceiptSHA256']
    assert structure['preparationReceiptSHA256'] == actual[paths['candidate']]
    assert structure['candidateAuditSHA256'] == actual[paths['audit']]
    for key in ('candidate', 'plan', 'parent', 'candidateManifest', 'parentManifest'):
        assert audit['evidenceSHA256'][str(paths[key].relative_to(ROOT))] == actual[paths[key]]
    assert plan['evidenceSHA256'][str(paths['parent'].relative_to(ROOT))] == actual[paths['parent']]
    assert plan['evidenceSHA256'][str(paths['parentManifest'].relative_to(ROOT))] == actual[paths['parentManifest']]
    assert plan['rootListUnchanged'] and not plan['newRoots']
    assert not candidate['entryRootsChanged'] and not candidate['executionBoundsChanged']
    assert candidate['staticInstructionCeilingUnchanged'] == audit['maximumStaticInstructions'] == 131072
    verify_maps(records, paths, actual)
    for group, digest in structure['compiledGroupSHA256'].items():
        path = paths['candidate'].parent / 'prepared' / ('PreparedGroup-' + group + '.c')
        assert actual[path] == digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('candidate', 'plan', 'audit', 'structure', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    paths = {name: receipt_path(getattr(args, name)) for name in ('candidate', 'plan', 'audit', 'structure')}
    output = args.output.resolve()
    for path in (*paths.values(), output):
        path.relative_to(BASE)
    assert not output.exists()
    records = {name: read(path) for name, path in paths.items()}
    paths['parent'] = Path(records['plan']['planningParentPath']).resolve() / 'receipt.json'
    paths['parent'].relative_to(BASE)
    records['parent'] = read(paths['parent'])
    paths['candidateManifest'] = paths['candidate'].parent / 'prepared/manifest.json'
    paths['parentManifest'] = paths['parent'].parent / 'prepared/manifest.json'
    own_sources = ('Scripts/audit_jsnow_structure_bindings.py', 'Scripts/check_jsnow_constructor_batch_model.py')
    report = dict(status='INCOMPLETE', sourceSHA256={name: sha(ROOT / name) for name in own_sources},
                  candidateReceiptSHA256=sha(paths['candidate']), planningReceiptSHA256=sha(paths['plan']),
                  candidateAuditSHA256=sha(paths['audit']), structureReceiptSHA256=sha(paths['structure']),
                  parentReceiptSHA256=sha(paths['parent']), compilerInvoked=False, guestExecuted=False,
                  originalGamePatched=False, savedFilesModified=False, gameFrameProduced=False, phoneUsed=False)
    try:
        for name in ('candidate', 'plan', 'audit', 'structure'):
            core.verify_files(paths[name].parent, records[name])
        referenced = set(paths.values()) | {ROOT / name for name in own_sources}
        for key in ('candidate', 'plan', 'audit', 'structure'):
            for field, root in (('sourceSHA256', ROOT), ('artifactSHA256', paths[key].parent), ('evidenceSHA256', ROOT)):
                referenced.update((root / name).resolve() for name in records[key].get(field, {}))
        for group in records['structure']['compiledGroupSHA256']:
            referenced.add(paths['candidate'].parent / 'prepared' / ('PreparedGroup-' + group + '.c'))
        for name in records['structure']['frozenHeaderSHA256']:
            path = BASE / 'gta-object-reset-startup-v1/sources/jsnow/Windows' / name
            assert sha(path) == records['structure']['frozenHeaderSHA256'][name]
            referenced.add(path)
        assert all(path.is_file() and not path.is_symlink() for path in referenced)
        actual = {path: sha(path) for path in sorted(referenced)}
        links(records, paths, actual)
        rejected = []
        controls = (
            ('candidate-plan-digest', 'candidate', 'planningReceiptSHA256', '0' * 64),
            ('candidate-parent-digest', 'candidate', 'previousPreparationReceiptSHA256', '0' * 64),
            ('plan-parent-digest', 'plan', 'previousPreparationReceiptSHA256', '0' * 64),
            ('candidate-parent-path', 'candidate', 'preparationParentPath', str(BASE / 'wrong-parent')),
            ('plan-parent-path', 'plan', 'planningParentPath', str(BASE / 'wrong-parent')),
            ('structure-candidate-digest', 'structure', 'preparationReceiptSHA256', '0' * 64),
            ('structure-audit-digest', 'structure', 'candidateAuditSHA256', '0' * 64),
        )
        mutations = []
        for label, owner, field, value in controls:
            bad = dict(records, **{owner: copy.deepcopy(records[owner])})
            bad[owner][field] = value
            mutations.append((label, bad))
        for owner, field in (('audit', 'sourceSHA256'), ('audit', 'evidenceSHA256'),
                             ('plan', 'evidenceSHA256'), ('structure', 'sourceSHA256'),
                             ('candidate', 'artifactSHA256')):
            bad = dict(records, **{owner: copy.deepcopy(records[owner])})
            first = next(iter(bad[owner][field]))
            bad[owner][field][first] = '0' * 64
            mutations.append((owner + '-' + field, bad))
        for label, bad in mutations:
            try:
                links(bad, paths, actual)
            except (AssertionError, KeyError, ValueError, TypeError):
                rejected.append(label)
            else:
                raise AssertionError('corrupted binding accepted: ' + label)
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        report.update(status=STATUS, inputSHA256={str(path.relative_to(ROOT)): digest for path, digest in actual.items()},
                      allFourReceiptSourcesAndArtifactsVerified=True, auditEvidenceAndSourcesVerified=True,
                      planningEvidenceVerified=True, immediateParentLinksVerified=True,
                      actualStructureAuditAndCandidateLinksVerified=True, rejectedControls=rejected,
                      routingChecksRerun=False, bodyBehaviorIndependentlyQualified=False)
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], inputs=len(report['inputSHA256']),
                          rejectedControls=report['rejectedControls'])))


if __name__ == '__main__':
    main()
