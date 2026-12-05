#!/usr/bin/env python3
"""Pure owned/root checks for one bounded post-stop IDIV operand request.

The retained data decoder may inspect paired code bytes; no game instructions,
compiler, runtime session, network or device operation is invoked.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

import check_jsnow_constructor_batch_model as core
import jsnow_post_stop_requests as retained
import jsnow_startup_input_requests as startup
import jsnow_signed_div_input_requests as extension

ROOT, BASE = core.ROOT, core.BASE
STATUS = 'EXACT_STOP_SIGNED_DIV_IMAGE_OPERAND_REQUESTS_OWNED_AND_ROOT_CHECKED_NOT_GUEST_EXECUTION'
SCHEMA = 'jsnow.signed-div-input-request-qualification/1'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def owned_raw(base=0x14261a1f0, code='f77b24'):
    registers=['0x0']*16;registers[3]=hex(base)
    window=dict(address=hex(extension.PC),bytes=len(bytes.fromhex(code)),readable=True,hex=code)
    return dict(status=9,stopAddress=hex(extension.PC),resumeAddress=hex(extension.PC),
        sliceSamples=[dict(ip=hex(extension.PC),registers=registers)],
        ownedPairedCode=dict(requestAdmitted=True,first=copy.deepcopy(window),second=copy.deepcopy(window)))


def owned_prior(raw, requests=None):
    requests=[] if requests is None else copy.deepcopy(requests)
    return dict(schema='owned-retained-request-envelope-not-root-plan',actualStop=extension.PC,
        requests=requests,requestLimit=retained.MAX_REQUESTS,rangeLimit=retained.MAX_RANGE,
        bothCopiesByteLimit=retained.MAX_BOTH_COPY_BYTES,
        bothCopiesBytesRequested=retained.validate_requests(requests))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(BASE)
    capture=BASE/'gta-unpack-memory-startup-v1'
    for protected in (capture,BASE/'registry-runtime-v2'):
        assert out!=protected and protected not in out.parents
    assert not out.exists(), 'Fresh directory required; retain failures'
    names=('Scripts/check_jsnow_signed_div_input_requests.py',
        'Scripts/jsnow_signed_div_input_requests.py','Scripts/jsnow_startup_input_requests.py',
        'Scripts/jsnow_post_stop_requests.py','Scripts/check_jsnow_constructor_batch_model.py')
    sources={name:sha(ROOT/name) for name in names}
    out.mkdir()
    report=dict(status='INCOMPLETE',schema=SCHEMA,sourceSHA256=sources,
        ownedChecks=[],rootChecks={},runtimeChanged=False,guestExecuted=False,originalGameExecuted=False,
        decoderSHA256=sha(retained.DECODER),dataDecoderOnly=True,
        originalGuestResumed=False,phoneUsed=False,networkUsed=False,
        compilerInvoked=False,newRuntimePermissionsGranted=False,
        actualDivisorInferred=False,requestLimit=32,rangeLimit=4096,bothCopiesByteLimit=262144)
    try:
        for name in names:
            target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((ROOT/name).read_bytes())

        def check(label, raw, prior, omitted=None, rejected=False):
            before=extension.encoded(raw);prior_before=extension.encoded(prior)
            try:
                result=extension._extend(raw,prior)
            except (ValueError,TypeError) as error:
                assert rejected, (label,str(error))
                report['ownedChecks'].append(dict(label=label,rejected=True,error=str(error),fullRawUnchanged=True,priorPlanUnchanged=True))
            else:
                assert not rejected, label
                candidate=result['signedDivisionInputCandidate']
                assert result['requests'][:len(prior['requests'])]==prior['requests']
                assert result['retainedRequestsUnchanged'] and result['retainedRequestCount']==len(prior['requests'])
                assert result['bothCopiesBytesRequested']==retained.validate_requests(result['requests'])
                assert not result['actualDivisorInferred'] and candidate['actualDivisor'] is None
                if omitted:
                    assert candidate['omitted']==omitted and result['extraInputBytesRequested']==0
                    assert result['requests']==prior['requests']
                else:
                    assert result['extraInputBytesRequested']==4 and 'omitted' not in candidate
                    assert result['requests'][-1]['address']==0x14261a214 and result['requests'][-1]['bytes']==4
                report['ownedChecks'].append(dict(label=label,rejected=False,omitted=omitted,extraBytes=result['extraInputBytesRequested'],fullRawUnchanged=True,priorPlanUnchanged=True))
            assert extension.encoded(raw)==before and extension.encoded(prior)==prior_before

        raw=owned_raw();check('exact-empty-prefix',raw,owned_prior(raw))
        prefix=[dict(address=retained.TITLE_IMAGE_BASE,bytes=4,reason='owned-prefix')]
        check('exact-existing-prefix-preserved',raw,owned_prior(raw,prefix))
        changed=copy.deepcopy(raw);changed['ownedPairedCode']['second']['hex']='f77b25'
        check('changed-paired-code-copy',changed,owned_prior(changed),rejected=True)
        wrong=owned_raw(code='f77b25')
        check('different-known-opcode',wrong,owned_prior(wrong),'exact-paired-instruction-unavailable')
        wrong=owned_raw(code='f77b')
        check('truncated-known-opcode',wrong,owned_prior(wrong),'exact-paired-instruction-unavailable')
        wrong=copy.deepcopy(raw);wrong['sliceSamples'][-1]['ip']='0x140962410'
        check('final-snapshot-ip-mismatch',wrong,owned_prior(wrong),rejected=True)
        wrong=copy.deepcopy(raw);wrong['stopAddress']='0x140962410'
        check('stop-resume-mismatch',wrong,owned_prior(wrong),rejected=True)
        for label,value in (('boolean-rbx',True),('negative-rbx',-1),('overwide-rbx','0x10000000000000000'),('malformed-rbx','0xxyz')):
            wrong=copy.deepcopy(raw);wrong['sliceSamples'][-1]['registers'][3]=value
            check(label,wrong,owned_prior(wrong),rejected=True)
        for label,base in (('heap-outside-image',0x7100000000),('host-outside-image',0x7fff12340000),
                           ('range-crosses-image-end',retained.TITLE_IMAGE_END-2-36),('unsigned-address-wrap',0xfffffffffffffff0)):
            wrong=owned_raw(base=base)
            check(label,wrong,owned_prior(wrong),'operand-outside-title-image')
        for label,address,count in (('exact-request-duplicate',0x14261a214,4),('partial-request-overlap',0x14261a212,4),
                                   ('page-request-overlap',0x14261a000,4096)):
            check(label,raw,owned_prior(raw,[dict(address=address,bytes=count,reason='owned-overlap')]),'operand-overlaps-retained-request')
        requests=[dict(address=retained.TITLE_IMAGE_BASE+n*4096,bytes=4096,reason='owned-full-quota') for n in range(32)]
        check('full-request-and-both-copy-caps',raw,owned_prior(raw,requests),'bounded-request-quota')
        captured=copy.deepcopy(raw)
        window=dict(address='0x14261a214',bytes=4,readable=True,hex='78563412')
        captured['ownedPairedOperand']=dict(requestAdmitted=True,first=copy.deepcopy(window),second=copy.deepcopy(window))
        check('paired-operand-already-captured',captured,owned_prior(captured),'paired-operand-range-already-captured')
        wrong=owned_prior(raw);wrong['rangeLimit']=8192
        check('expanded-range-profile',raw,wrong,rejected=True)
        wrong=owned_prior(raw,prefix);wrong['bothCopiesBytesRequested']=0
        check('incorrect-retained-charge',raw,wrong,rejected=True)
        wrong=copy.deepcopy(raw);wrong['resumeAddress']=wrong['stopAddress']='0x140962410';wrong['sliceSamples'][-1]['ip']='0x140962410'
        prior=owned_prior(wrong);prior['actualStop']=0x140962410
        check('other-stop-not-extended',wrong,prior,'not-known-exact-stop')

        receipt_path=capture/'receipt.json';receipt=core.read(receipt_path);core.verify_files(capture,receipt)
        assert receipt['stage']=='complete' and 'OBSERVED_NOT_GAMEPLAY' in receipt['status']
        raw=receipt['result'];assert raw==core.read(capture/'reentry.stdout')
        assert raw['stopAddress']==raw['resumeAddress']=='0x14096240f'
        before=extension.encoded(raw)
        prior=startup.plan(raw);prior_before=extension.encoded(prior)
        merged=extension.plan(raw)
        assert extension.encoded(raw)==before and extension.encoded(prior)==prior_before
        assert merged['requests'][:len(prior['requests'])]==prior['requests']
        assert merged['schema']==extension.SCHEMA and merged['retainedRequestsUnchanged']
        assert merged['retainedPlanSHA256']==hashlib.sha256(prior_before).hexdigest()
        assert merged['extraInputBytesRequested'] in (0,4)
        assert merged['bothCopiesBytesRequested']==retained.validate_requests(merged['requests'])
        candidate=merged['signedDivisionInputCandidate'];assert candidate['address']==0x14261a214
        assert candidate['exactPairedInstruction'] and candidate['sameFinalRegisterState']
        assert candidate['actualDivisor'] is None and not merged['actualDivisorInferred']
        report['captureReceiptSHA256']=sha(receipt_path)
        report['captureRawSHA256']=hashlib.sha256(before).hexdigest()
        report['rootChecks']=dict(fullRawUnchanged=True,retainedPlanUnchanged=True,
            retainedRequestsUnchanged=True,exactFinalInstructionAndRBXBound=True,
            actualDivisorInferred=False,retainedRequestCount=len(prior['requests']),
            newRequestCount=len(merged['requests']),extraInputBytesRequested=merged['extraInputBytesRequested'],
            bothCopiesBytesRequested=merged['bothCopiesBytesRequested'],candidate=candidate)
        report['inheritedBoundsChecks']=retained.check_bounds()
        (out/'root-request-plan.json').write_text(json.dumps(merged,indent=2)+'\n')
        assert all(sha(ROOT/name)==digest for name,digest in sources.items())
        assert sha(receipt_path)==report['captureReceiptSHA256']
        report['ownedControlCount']=len(report['ownedChecks'])
        report['ownedRejectedControls']=sum(item['rejected'] for item in report['ownedChecks'])
        report['ownedOmissionControls']=sum(bool(item.get('omitted')) for item in report['ownedChecks'])
        report['status']=STATUS
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(path.relative_to(out)):sha(path) for path in out.rglob('*') if path.is_file() and path.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],ownedControls=report['ownedControlCount'],root=report['rootChecks'])))


if __name__=='__main__':
    main()
