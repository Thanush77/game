"""Exact, image-only read plan for the reached original header initializer.

This is a local diagnostic after the irreversible guest stop. It does not
admit executable coverage, infer helper success or resume the guest.
"""
import copy

import check_jsnow_constructor_batch_model as core
import jsnow_post_stop_requests as retained

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
INVESTIGATION = BASE/'header-initializer-investigation-v1.json'
STOP = '0x14013c00c'
RANGES = (
    (0x141f25000, 'Original caller reads DWORD at0x141f25b28.'),
    (0x1419c5000, 'Original caller passes bounded sources0x1419c5720 and0x1419c5730.'),
    (0x1417fa000, 'Original caller transfers to fill0x1417fa3d0 and copy0x1417fa8d8; paths unqualified.'),
    (0x1421f5000, 'Current RCX0x1421f5330 object extends2768 bytes inside this page.'),
    (0x142f76000, 'Original fill helper reads feature DWORD0x142f7660c; path unqualified.'),
)


def validate_plan(value):
    if not isinstance(value, dict) or value.get('status') != 'EXACT_HEADER_DEPENDENCIES_LOCAL_POST_STOP_PLAN':
        raise ValueError('not this stopped-session read plan')
    expected = [dict(address=address, bytes=4096, reason=reason) for address, reason in RANGES]
    if value.get('requests') != expected:
        raise ValueError('plan differs from original-code-derived image ranges')
    charged = retained.validate_requests(value['requests'])
    if charged != 40960 or value.get('bothCopyBytes') != charged:
        raise ValueError('wrong paired byte charge')
    if value.get('guestExecutionResumed') is not False or value.get('helperResultsSupplied') is not False:
        raise ValueError('diagnostic-only semantics required')
    return charged


def plan(raw):
    analysis = read(INVESTIGATION)
    core.verify_files(INVESTIGATION.parent, analysis)
    if analysis.get('status') != 'NEXT_ORIGINAL_HEADER_INITIALIZER_CAPTURED_DEPENDENCIES_IDENTIFIED_NOT_PREPARED':
        raise ValueError('original dependency investigation required')
    if raw.get('status') != 10 or any(raw.get(key) != STOP for key in ('resumeAddress', 'stopAddress', 'stopTarget')):
        raise ValueError('different actual original stop')
    if raw.get('nativeInstructions') != 14503870564 or raw.get('apiCalls') != 30559:
        raise ValueError('different bounded original execution')
    if raw.get('interpreterInstructions') != 0 or raw.get('apiTraceTruncated') or raw.get('observationWallLimitReached'):
        raise ValueError('unqualified original observation')
    final = raw['sliceSamples'][-1]
    if final.get('ip') != STOP or final['registers'][1] != '0x1421f5330':
        raise ValueError('different current object')
    body = retained._captured(retained._paired_spans(raw), int(STOP,16), analysis['bytes'])
    if body.hex() != analysis['originalHex']:
        raise ValueError('different or unpaired original caller bytes')
    if analysis['literalCallerFillLengths'] != [32,128,128,2048,128,128]:
        raise ValueError('unexpected fill requirements')
    value = dict(status='EXACT_HEADER_DEPENDENCIES_LOCAL_POST_STOP_PLAN',
        investigationSHA256=sha(INVESTIGATION),
        requests=[dict(address=address,bytes=4096,reason=reason) for address,reason in RANGES],
        bothCopyBytes=40960, guestExecutionResumed=False, helperResultsSupplied=False,
        inputValuesInvented=False, originalGameChanged=False)
    validate_plan(value)
    return value


def qualify(output):
    if output.exists():
        raise ValueError('fresh qualification output required')
    capture = BASE/'gta-record-array-startup-v1'
    receipt = read(capture/'receipt.json')
    core.verify_files(capture, receipt)
    raw = receipt['result']
    value = plan(raw)
    rejected = []
    for field, replacement in (
        ('status', 0), ('resumeAddress','0x14013c00d'),
        ('stopAddress','0x14013c00d'), ('stopTarget','0x14013c00d'),
        ('nativeInstructions',14503870565),('apiCalls',30560),
        ('interpreterInstructions',1),('apiTraceTruncated',True),
        ('observationWallLimitReached',True),
    ):
        bad = dict(raw, **{field:replacement})
        try: plan(bad)
        except (ValueError,AssertionError): rejected.append(field)
        else: raise AssertionError('altered stopped result accepted: '+field)
    for index in range(len(RANGES)):
        bad = copy.deepcopy(value)
        bad['requests'][index]['address'] += 4096
        try: validate_plan(bad)
        except ValueError: rejected.append('page'+str(index))
        else: raise AssertionError('altered dependency page accepted')
    for field,replacement in (('bothCopyBytes',40959),('guestExecutionResumed',True),('helperResultsSupplied',True)):
        bad = dict(value, **{field:replacement})
        try: validate_plan(bad)
        except ValueError: rejected.append(field)
        else: raise AssertionError('altered plan accepted')
    proof = dict(status='EXACT_HEADER_DEPENDENCY_IMAGE_PLAN_AND_REJECTED_STOP_BINDINGS_QUALIFIED_NOT_GAMEPLAY',
        sourceSHA256={'Scripts/jsnow_header_dependency_requests.py':sha(ROOT/'Scripts/jsnow_header_dependency_requests.py'),
                      'Scripts/jsnow_post_stop_requests.py':sha(ROOT/'Scripts/jsnow_post_stop_requests.py')},
        captureReceiptSHA256=sha(capture/'receipt.json'),plan=value,rejectedControls=rejected,
        newGuestRun=False,runtimeReaderRequalified=False,gameFrameProduced=False,phoneUsed=False)
    import json
    output.write_text(json.dumps(proof,indent=2)+'\n')
    return proof


if __name__ == '__main__':
    import json
    proof=qualify(BASE/'header-dependency-plan-qualified-v1.json')
    print(json.dumps(dict(status=proof['status'],requests=len(proof['plan']['requests']),
                         rejected=len(proof['rejectedControls']))))
