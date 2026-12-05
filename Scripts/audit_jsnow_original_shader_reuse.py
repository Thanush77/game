#!/usr/bin/env python3
"""Read-only reuse hypothesis audit of previously bound original GTA shaders.

No archive decryption, game execution, shader replacement or phone operation.
Static component counts are not operation timings, saved work or game coverage.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'jsnow/Bakery'))
from shader_reuse_audit import analyze


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, reason):
    if not ok: raise ValueError(reason)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, required=True, help='existing original-material input directory')
    parser.add_argument('--controls', type=Path, required=True, help='dependency-auditor controls receipt')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    source, controls = args.inputs.resolve(strict=True), args.controls.resolve(strict=True)
    prior_path = source/'receipt.json'; prior = json.loads(prior_path.read_bytes())
    require(prior['status'] == 'ACTUAL_GTA_ORIGINAL_DRAW_PROGRAM_INPUTS_BOUND_NOT_COMPILED_OR_RENDERED', 'original input status')
    proof = json.loads(controls.read_bytes())
    require(proof['status'] == 'READ_ONLY_DEPENDENCY_ANALYSIS_CONTROLS_CHECKED_NOT_SHADER_EXECUTION', 'auditor qualification status')
    for name, expected in proof['sourceSHA256'].items():
        require(sha(ROOT/name) == expected, 'changed auditor qualification source: '+name)
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=False); out.chmod(0o700)
    names = ['Scripts/audit_jsnow_original_shader_reuse.py', 'jsnow/Bakery/shader_reuse_audit.py', 'jsnow/Bakery/rage_fxc.py']
    bindings = {str(prior_path): sha(prior_path), str(controls): sha(controls)}
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        inputReceiptSHA256=sha(prior_path), controlsReceiptSHA256=sha(controls),
        sourceSHA256={n:sha(ROOT/n) for n in names}, rows=[],
        originalsChanged=False, originalGameExecuted=False, phoneUsed=False,
        reuseAdmitted=False, codeTransformed=False, savingsMeasured=False,
        gameFrameProduced=False, gameplayQualified=False, fps120Qualified=False,
        phone10PercentQualified=False, fiveHourHeatQualified=False)
    try:
        seen = set()
        for entry in prior['programs']:
            digest = entry['sha256']
            require(len(digest) == 64 and all(c in '0123456789abcdef' for c in digest), 'input digest')
            require(entry['file'] == digest+'.dxbc' and digest not in seen, 'input identity/duplicate')
            seen.add(digest)
            path = source/entry['file']
            require(not path.is_symlink() and path.is_file(), 'input type')
            require(path.stat().st_size == entry['bytes'] and sha(path) == digest, 'input size/hash')
            require(prior['artifactSHA256'][entry['file']] == digest, 'previous artifact binding')
            bindings[str(path)] = digest
            row = dict(name=entry['name'], stage=entry['stage'], shaderSHA256=digest,
                       previousInputFile=entry['file'], shaderBytes=entry['bytes'])
            try:
                result = analyze(path.read_bytes(), entry['stage'])
            except ValueError as e:
                row.update(status='OUTSIDE_READ_ONLY_AUDIT_PROFILE', reason=str(e))
            else:
                artifact = digest+'.dependencies.json'
                (out/artifact).write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
                row.update(status='READ_DEPENDENCIES_RECORDED_NOT_REUSE_QUALIFIED', artifact=artifact,
                    **{k:result[k] for k in ('componentNodes', 'liveComponentNodes',
                        'uniformCandidateComponentNodes', 'literalOnlyComponentNodes', 'dynamicComponentNodes')},
                    outputDependencies=sorted({d for v in result['outputs'] for d in v['dependencies']}),
                    coverageEffects=len(result['effects']))
            report['rows'].append(row)
        for path, expected in bindings.items(): require(sha(Path(path)) == expected, 'input changed during audit')
        for name, expected in report['sourceSHA256'].items(): require(sha(ROOT/name) == expected, 'source changed during audit')
        audited = [r for r in report['rows'] if 'componentNodes' in r]
        report['summary'] = dict(originalPrograms=len(seen), auditedPrograms=len(audited),
            outsideProfile=len(seen)-len(audited),
            **{k:sum(r[k] for r in audited) for k in ('liveComponentNodes', 'uniformCandidateComponentNodes',
                                                      'literalOnlyComponentNodes', 'dynamicComponentNodes')},
            outsideProfileReasons=dict(Counter(r['reason'].split('@')[0] for r in report['rows'] if 'reason' in r)),
            limitation='Selected grass/sky programs, not scene invocation frequencies, full-game shaders or measured cost')
        report['inputSHA256'] = bindings
        report['artifactSHA256'] = {p.name:sha(p) for p in out.glob('*.dependencies.json')}
        report['status'] = 'ORIGINAL_GTA_SELECTED_SHADER_DEPENDENCIES_AUDITED_NOT_OPTIMIZED_OR_EXECUTED'
    except BaseException as e:
        report['failure'] = type(e).__name__+': '+str(e); raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(report, indent=2, sort_keys=True)+'\n')
    print(json.dumps(dict(status=report['status'], summary=report['summary'])))


if __name__ == '__main__': main()
