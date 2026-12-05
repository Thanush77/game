#!/usr/bin/env python3
"""Associate actual FXC pass programs with existing Metal candidates.

Coverage audit only. No draw call, resource layout or complete pipeline follows.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def analyze(effects, candidates):
    assert effects['status'] == 'ACTUAL_ORIGINAL_GTA_EFFECT_RECORDS_AND_TECHNIQUE_PROGRAM_LINKS_PARSED_NOT_RENDERED'
    assert candidates['status'] == 'ACTUAL_ORIGINAL_GTA_IOS_SHADER_CANDIDATES_COMPILED_NOT_GAMEPLAY'
    assert effects['prefixReceiptSHA256'] == candidates['prefixReceiptSHA256']
    assert effects['intakeReceiptSHA256'] == candidates['intakeReceiptSHA256']
    shaders = {row['programSHA256']: row for row in candidates['candidates']}
    assert len(shaders) == len(candidates['candidates']) == 2
    original = {row['path']: row for row in effects['originals']}
    selected = {}
    for row in candidates['bindings']:
        effect = original[row['fxc']]
        assert row['fxcSHA256'] == effect['originalSHA256'] and row['archiveSHA256'] == effect['archiveSHA256']
        key = (row['fxc'], row['stage'], row['slot'])
        assert key not in selected
        selected[key] = row
    bound, passes, complete, next_draw = [], 0, [], []
    for effect in effects['originals']:
        for technique in effect['techniques']:
            for index, passed in enumerate(technique['passes']):
                passes += 1
                stage_results = []
                for binding in passed['bindings']:
                    if binding is None:
                        continue
                    key = (effect['path'], binding['stage'], binding['slot'])
                    candidate = selected.get(key)
                    if candidate:
                        assert candidate['sha256'] == binding['sha256'] and candidate['name'] == binding['name']
                        assert candidate['parentOffset'] == binding['offset'] and candidate['bytes'] == binding['bytes']
                        compiled = shaders[binding['sha256']]
                        assert compiled['compilerExit'] == 0 and compiled['originalStage'] == binding['stage']
                        assert not compiled['runtimeBindingQualified'] and not compiled['visualEquivalenceQualified']
                        bound.append(dict(fxc=effect['path'], technique=technique['name'], passIndex=index,
                                          **binding, metalLibrarySHA256=compiled['outputSHA256']))
                    stage_results.append(dict(**binding, metalCandidateAvailable=bool(candidate)))
                if stage_results and all(row['metalCandidateAvailable'] for row in stage_results):
                    complete.append(dict(fxc=effect['path'], technique=technique['name'], passIndex=index))
                if technique['name'] == 'draw':
                    next_draw.append(dict(fxc=effect['path'], passIndex=index, originalPrograms=stage_results))
    # Every saved compiled binding must appear in at least one actual technique.
    assert set(selected) == {(row['fxc'], row['stage'], row['slot']) for row in bound}
    return dict(status='ACTUAL_GTA_METAL_CANDIDATES_BOUND_TO_ORIGINAL_EFFECT_PASSES_NOT_RENDERED',
        originalEffects=len(effects['originals']), originalPrograms=sum(row['shaderPrograms'] for row in effects['originals']),
        originalTechniques=sum(len(row['techniques']) for row in effects['originals']), originalPasses=passes,
        compiledProgramCount=len(shaders), compiledSlotBindings=len(selected), actualTechniqueBindings=bound,
        passesWithAllNonzeroStagesCompiled=complete, namedDrawPasses=next_draw,
        completePipelineOrDrawQualified=False, resourceLayoutsValidated=False, renderStatesValidated=False,
        firstSceneProduced=False, gameExecuted=False, phoneUsed=False, gameplayQualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['effects', 'candidates', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    effects, candidates = read(args.effects), read(args.candidates)
    for record in [effects, candidates]:
        for name, digest in record['sourceSHA256'].items():
            assert sha(ROOT / name) == digest, name
    for name, digest in candidates['artifactSHA256'].items():
        assert sha(args.candidates.parent / name) == digest, name
    report = analyze(effects, candidates)
    rejected = []
    for name in ['wrongProgramHash', 'wrongProgramSlot', 'wrongOffset', 'changedParentEffect', 'candidateCompileFailed']:
        altered = copy.deepcopy(candidates)
        if name == 'wrongProgramHash':
            altered['bindings'][0]['sha256'] = '00' * 32
        elif name == 'wrongProgramSlot':
            altered['bindings'][0]['slot'] = 254
        elif name == 'wrongOffset':
            altered['bindings'][0]['parentOffset'] += 1
        elif name == 'changedParentEffect':
            altered['bindings'][0]['fxcSHA256'] = '00' * 32
        else:
            altered['candidates'][0]['compilerExit'] = 4
        try:
            analyze(effects, altered)
        except (AssertionError, KeyError):
            rejected.append(name)
        else:
            raise AssertionError('Altered association admitted: ' + name)
    report.update(effectsReceiptSHA256=sha(args.effects), candidatesReceiptSHA256=sha(args.candidates),
        sourceSHA256={str(Path(__file__).resolve().relative_to(ROOT)): sha(Path(__file__))},
        changedAssociationsRejected=rejected, rawEvidenceModified=False)
    with args.output.open('x') as output:
        output.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ['status', 'originalEffects', 'originalPrograms', 'originalTechniques',
          'originalPasses', 'compiledProgramCount', 'compiledSlotBindings', 'passesWithAllNonzeroStagesCompiled']}))


if __name__ == '__main__':
    main()
