#!/usr/bin/env python3
"""Close the independent method oracle's return/AF/TLS-width coverage gaps."""
import argparse
import json
from pathlib import Path
import subprocess
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    prior = BASE/'virtual-method-qualified-v1'
    qualification = read(prior/'receipt.json')
    core.verify_files(prior, qualification)
    assert qualification['status'] == 'ORIGINAL_VIRTUAL_METHOD_INTEL_BOUNDED_HANDOFFS_TLS_MODEL_AND_ROUTES_QUALIFIED_NOT_GAMEPLAY'
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out.mkdir(exist_ok=False)
    names = ('Scripts/check_jsnow_virtual_method_returns.py', 'Tests/PreparedCapturedVirtualMethodReturnChecks.c',
             'Tests/PreparedCapturedVirtualMethodChecks.c', 'Tests/PreparedVirtualMethodNative.S')
    result = dict(status='INCOMPLETE', priorQualificationSHA256=sha(prior/'receipt.json'),
                  sourceSHA256={n: sha(ROOT/n) for n in names}, commands=[], checks=[],
                  originalGamePatched=False, runtimeChanged=False, generatedMethodChanged=False,
                  continuationInputsOwnedNotGameEvidence=True, unknownCalleeResultsInvented=False,
                  originalGSReadUsesOwnedModelOnly=True, gameFrameProduced=False, phoneUsed=False)
    lane = ROOT/'Reports/local/wine-pipeline.log'
    def run(command, label):
        command = list(map(str, command));result['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as so, (out/(label+'.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=180)
        return (out/(label+'.stdout')).read_text()
    with lane.open('a') as log:
        log.write('\nJSNOW VIRTUAL METHOD RETURNS sole qualification lane '+out.name+'\n')
    try:
        for name in ('CapturedVirtualMethodInputs.h', 'CapturedVirtualMethodProgram.c'):
            (out/name).write_bytes((prior/name).read_bytes())
            assert sha(out/name) == qualification['artifactSHA256'][name]
        helpers = (ROOT/'Tests/PreparedCapturedVirtualMethodChecks.c').read_text()
        marker = 'int main(void){unsigned intel=0,tls=0,rejected=0;\n'
        assert helpers.count(marker) == 1
        # Copy the exact qualified helper prefix, omitting the old main instead
        # of renaming it or suppressing a nonvoid-function compiler warning.
        (out/'CapturedVirtualMethodOracleHelpers.h').write_text(helpers[:helpers.index(marker)])
        for opt in ('O1', 'O3'):
            binary = out/('functional-'+opt)
            run(['xcrun', 'clang', '-std=c11', '-'+opt, '-g', '-mno-red-zone', '-Wall', '-Wextra', '-Werror',
                 '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', ROOT/'jsnow/Windows', '-I', out,
                 out/'CapturedVirtualMethodProgram.c', ROOT/'Tests/PreparedCapturedVirtualMethodReturnChecks.c',
                 ROOT/'Tests/PreparedVirtualMethodNative.S', '-o', binary], opt+'-build')
            proof = json.loads(run([binary], opt+'-run'))
            assert proof == dict(strictIntelBoundedCases=672, intelOwnedReturnContinuations=256,
                                 ownedFullTLSCases=224, definedAuxiliaryFlagChecked=True,
                                 upperByteOnlyTLSValuesChecked=True, unknownCalleeResultsInvented=False, gameplay=False)
            result['checks'].append(dict(optimization=opt, functional=proof))
        result['status'] = 'ORIGINAL_VIRTUAL_METHOD_RETURN_FLAGS_TLS_WIDTH_ORACLES_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        result['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        for name in names:
            dest = out/'sources'/name;dest.parent.mkdir(parents=True, exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        result['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(result, indent=2)+'\n')
        with lane.open('a') as log:
            log.write('JSNOW VIRTUAL METHOD RETURNS DONE '+result['status']+' lane released\n')
    print(json.dumps(dict(status=result['status'], checks=result['checks'])))


if __name__ == '__main__':
    main()
