"""Prove the dependency-only observer addition and retain all prior captures."""
import copy
import hashlib
from pathlib import Path

from build_jsnow_constructor_dependencies_observer import derive
from compare_jsnow_constructor_intake import ROOT, BASE, compare as intake_compare, load_inputs, read, sha
from jsnow_btr_provenance import verify

DEPENDENCY_FIELDS = ('constructorDependencyIntakeAtStop',
    'constructorDependencyIntakeCPUResultAndSnapshotUnchanged', 'constructorDependencyIntakePlanSHA256')


def load_dependencies():
    inputs = load_inputs()
    prior = BASE / 'gta-constructor-intake-startup-v1'
    before = read(prior / 'receipt.json')
    verify(prior, before)
    validation = read(BASE / 'constructor-capture-validation-v1.json')
    verify(BASE, validation)
    assert validation['captureReceiptSHA256'] == sha(prior / 'receipt.json')
    assert intake_compare(inputs, before, (prior / 'OwnedStartupConsumer.c').read_text()) == validation['comparison']
    plan_path = BASE / 'constructor-dependency-intake-plan-v1.json'
    plan = read(plan_path)
    verify(BASE, plan)
    assert plan['captureReceiptSHA256'] == sha(prior / 'receipt.json')
    assert plan['manifestSHA256'] == before['manifestSHA256']
    source = derive((prior / 'OwnedStartupConsumer.c').read_text(), plan, sha(plan_path))
    return dict(inputs=inputs, before=before, beforeSHA256=sha(prior / 'receipt.json'),
        plan=plan, planSHA256=sha(plan_path), expectedSource=source,
        expectedSourceSHA256=hashlib.sha256(source.encode()).hexdigest())


def compare(evidence, after, source):
    before, plan = evidence['before'], evidence['plan']
    snapshot = copy.deepcopy(after)
    assert source == evidence['expectedSource']
    assert after['harnessSHA256'] == evidence['expectedSourceSHA256']
    assert after['previousStartupReceiptSHA256'] == evidence['beforeSHA256']
    assert after['constructorDependencyPlanSHA256'] == evidence['planSHA256']
    assert after['harnessChange'] == dict(kind='two-existing-policy-post-stop-dependency-read-batches',
        previousHarnessSHA256=before['harnessSHA256'], planSHA256=evidence['planSHA256'],
        headerSHA256=sha(ROOT / 'Tests/PreparedConstructorIntake.h'),
        existing76Plus116ReadsPreserved=True, insideExistingFullCPUResultSnapshotCheck=True)
    assert after['harnessUnchanged'] is False and after['harnessUnchangedFromPrevious'] is False
    result = after['result']
    assert result['constructorDependencyIntakeCPUResultAndSnapshotUnchanged'] is True
    assert result['constructorDependencyIntakePlanSHA256'] == evidence['planSHA256']
    group = result['constructorDependencyIntakeAtStop']
    assert set(group) == {'requestCount', 'requestedBytes', 'batches'}
    assert group['requestCount'] == plan['requestCount'] == 191
    assert group['requestedBytes'] == plan['requestedBytes'] == 776800
    assert len(group['batches']) == len(plan['batches']) == 2
    overlapping = result['terminalImageObservation']['windows'] + result['constructorIntakeAtStop']['windows']
    readable, denied = 0, []
    for index, (requests, batch) in enumerate(zip(plan['batches'], group['batches'], strict=True)):
        assert set(batch) == {'batch', 'constructorIntakeAtStop'} and batch['batch'] == index
        capture = batch['constructorIntakeAtStop']
        assert set(capture) == {'requestCount', 'requestedBytes', 'windows'}
        assert capture['requestCount'] == len(requests) <= 128
        assert capture['requestedBytes'] == sum(r['bytes'] for r in requests) <= 524288
        assert len(capture['windows']) == len(requests)
        for slot, (request, record) in enumerate(zip(requests, capture['windows'], strict=True)):
            window = record['window']
            assert set(record) == {'requestAdmitted', 'window'}
            assert set(window) == {'address', 'bytes', 'readable', 'hex'}
            assert type(record['requestAdmitted']) is bool and type(window['readable']) is bool
            assert (window['address'], window['bytes']) == (request['address'], request['bytes'])
            raw, address = bytes.fromhex(window['hex']), int(window['address'], 16)
            if not record['requestAdmitted'] or not window['readable']:
                assert not raw and not window['readable']
                denied.append(dict(batch=index, slot=slot, address=window['address']))
                continue
            assert len(raw) == window['bytes']
            readable += 1
            for previous in overlapping:
                other = previous['window']
                if not previous['requestAdmitted'] or not other['readable']:
                    continue
                start, data = int(other['address'], 16), bytes.fromhex(other['hex'])
                lo, hi = max(address, start), min(address + len(raw), start + len(data))
                if lo < hi:
                    assert raw[lo - address:hi - address] == data[lo - start:hi - start]
            overlapping.append(record)
    assert result['constructorIntakeAtStop'] == before['result']['constructorIntakeAtStop']
    # Exact derivation proves the new observer first. A private view then
    # restores only historical observer/lineage labels and removes the three
    # independently checked output fields, so the old strict checker applies.
    view = copy.deepcopy(after)
    for key in ('previousStartupReceiptSHA256', 'harnessSHA256', 'harnessChange',
                'harnessUnchanged', 'harnessUnchangedFromPrevious'):
        view[key] = before[key]
    for key in DEPENDENCY_FIELDS:
        del view['result'][key]
    assert view['result'] == {k: v for k, v in result.items() if k not in DEPENDENCY_FIELDS}
    preserved = intake_compare(evidence['inputs'], view, evidence['inputs']['expectedHarness'])
    assert after == snapshot
    return dict(priorCaptureComparison=preserved, readableDependencyRequests=readable,
        deniedDependencyRequests=denied, all191RequestsPolicyChecked=True,
        old76Plus116CapturesPreserved=True, readerAndGuestPermissionsUnchanged=True,
        independentNewOutputFields=list(DEPENDENCY_FIELDS), comparisonOnlyObserverLineageView=True,
        rawEvidenceModified=False, nativeBudgetDelta=0, apiDispatchDelta=0,
        newExecutionProgress=False, gameFrameProduced=False)
