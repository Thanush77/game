"""Extend the retained read-only plan with RIP-relative data candidates.

This avoids replaying the entire startup just to acquire obvious literal data
references from a captured stopped body. Candidates are not proven accesses.
The unchanged checked reader, image limits and irreversible stop still apply.
"""
from pathlib import Path
import json

import check_jsnow_constructor_batch_model as core
import jsnow_post_stop_requests as retained

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def plan(raw):
    result=retained.plan(raw)
    spans=retained._paired_spans(raw)
    references=[];decoder=retained._StreamDecoder()
    try:
        for instruction in result['body']['instructions']:
            code=bytes.fromhex(instruction['hex']);operation=decoder.one(code)
            assert operation['length']==len(code)
            if operation.get('ripRelative'):
                address=instruction['address']+len(code)+operation['displacement']
                references.append(dict(source=instruction['address'],address=address,
                    classification='RIP-relative-data-or-address-candidate-not-proven-accessed'))
            if operation['opcode']==0xe9:
                address=instruction['address']+len(code)+operation['displacement']
                references.append(dict(source=instruction['address'],address=address,
                    classification='direct-tail-target-candidate-not-proven-reached'))
    finally:decoder.close()
    requests=result['requests'];seen={item['address']for item in requests}
    for reference in references:
        address=reference['address']
        if not retained._in_image(address):
            reference['omitted']='outside-title-image';continue
        page=address&~4095;count=min(4096,retained.TITLE_IMAGE_END-page)
        if page in seen:
            reference['omitted']='page-already-requested';continue
        if len(retained._captured(spans,page,count))==count:
            reference['omitted']='paired-page-already-captured';continue
        if len(requests)>=32:
            reference['omitted']='bounded-request-quota';continue
        requests.append(dict(address=page,bytes=count,
            reason=reference['classification']+' at'+hex(reference['source'])))
        seen.add(page);reference['requestedPage']=page
    result.update(schema='jsnow.bounded-local-post-stop-input-candidates/1',
        retainedPlannerSHA256=sha(ROOT/'Scripts/jsnow_post_stop_requests.py'),
        sourceSHA256=sha(Path(__file__)),literalCandidates=references,
        bothCopiesBytesRequested=retained.validate_requests(requests),
        originalGuestResumed=False,newRuntimePermissionsGranted=False)
    return result


def main():
    output=BASE/'startup-input-request-plan-qualified-v1.json';assert not output.exists()
    folder=BASE/'gta-record-array-startup-v1';receipt=read(folder/'receipt.json')
    core.verify_files(folder,receipt)
    raw=receipt['result'];value=plan(raw)
    pages={item['address']for item in value['requests']}
    assert {0x141f25000,0x1419c5000}<=pages
    assert {item['address']for item in retained.plan(raw)['requests']}<=pages
    assert value['bothCopiesBytesRequested']==len(pages)*8192 and len(pages)<=32
    checked=retained.check_bounds()
    # A changed copy must not be used to infer any source address.
    import copy
    broken=copy.deepcopy(raw)
    def alter(value):
        if isinstance(value,dict):
            if isinstance(value.get('first'),dict)and value['first'].get('readable'):
                value['second']['hex']='ff'+value['second']['hex'][2:];return True
            return any(alter(child)for child in value.values()if isinstance(child,(dict,list)))
        if isinstance(value,list):return any(alter(child)for child in value)
        return False
    assert alter(broken)
    try:plan(broken)
    except ValueError:checked['changedPairedCodeRejected']=True
    else:raise AssertionError('changed paired source accepted')
    proof=dict(status='RETAINED_BOUNDED_PLANNER_PLUS_ORIGINAL_RIP_INPUT_CANDIDATES_QUALIFIED_NOT_GAMEPLAY',
        sourceSHA256={name:sha(ROOT/name)for name in ('Scripts/jsnow_startup_input_requests.py','Scripts/jsnow_post_stop_requests.py')},
        captureReceiptSHA256=sha(folder/'receipt.json'),plan=value,checks=checked,
        runtimeChanged=False,originalGuestResumed=False,gameExecuted=False,phoneUsed=False)
    output.write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps(dict(status=proof['status'],requests=len(pages),checks=checked)))


if __name__=='__main__':main()
