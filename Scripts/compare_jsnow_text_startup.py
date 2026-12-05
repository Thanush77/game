#!/usr/bin/env python3
"""Extend the strict prefix comparison with one proved security-cookie residual.

GetLastError call114 takes no arguments. Its RAX input is still checked: GTA's
literal prologue computes cookie XOR RSP and stores the same word on the stack.
Both independent clock-derived cookies and both captured stack words must agree
before this single field can be normalized in a comparison copy.
"""
import copy
from replay_jsnow_startup_window import compare_prefix as strict_prefix
from analyze_jsnow_spin_transition import lookup_prefix


def residual(record,manifest):
    result=record['result'];call=result['apiTrace'][113]
    assert call['call']==114 and call['function']=='GetLastError' and call['ip']=='0x1418087d6'
    assert call['handled']==1 and call['raxAfter']=='0x0'
    assert call['lastErrorBefore']==call['lastErrorAfter']==0
    for address,expected in [(0x141810552,'488b0527d16600'),(0x141810559,'4833c4'),(0x14181055c,'4889442438')]:
        op=manifest['operations'][str(address-0x140000000)]
        assert op['bytes']==op['guardExpectedBytes']==expected
    # Literal nested prologues consume E8 bytes from the outer RSP to this API.
    prologues=[(0x141810564,'e8c7f9ffff'),(0x14180ff30,'4053'),(0x14180ff32,'4883ec40'),
        (0x14180ff3f,'e8f8a9feff'),(0x1417fa93c,'4053'),(0x1417fa93e,'4883ec20'),
        (0x1417fa952,'e851de0000'),(0x1418087a8,'4053'),(0x1418087aa,'4883ec20'),
        (0x1418087ae,'e819000000'),(0x1418087d1,'57'),(0x1418087d2,'4883ec20'),
        (0x1418087d6,'ff15e0bb0c00')]
    for address,expected in prologues:
        op=manifest['operations'][str(address-0x140000000)]
        assert op['bytes']==op['guardExpectedBytes']==expected
    consumed=8+8+64+8+8+32+8+8+32+8+8+32+8
    assert consumed==0xe8
    outer_rsp=int(call['stackPointer'],16)+consumed
    assert outer_rsp==0x7000fe80
    arithmetic=lookup_prefix(record,manifest['operations'])
    cookie=int(arithmetic['cookie'],16);expected=cookie^outer_rsp
    assert int(call['raxBefore'],16)==expected
    memory=result['finalCodeObservation']['stackMemory'];assert memory['readable']
    raw=bytes.fromhex(memory['hex']);index=outer_rsp+0x38-int(memory['address'],16)
    assert 0<=index<=len(raw)-8
    assert int.from_bytes(raw[index:index+8],'little')==expected
    return dict(call=114,ip=call['ip'],cookie=hex(cookie),outerRsp=hex(outer_rsp),
        stackAddress=hex(outer_rsp+0x38),expectedRaxBefore=hex(expected),
        capturedStackWordMatches=True,rawRaxIsNotAnApiParameter=True,
        stackDerivationLiteralInstructionCount=len(prologues))


def compare_prefix(before,after,manifest):
    proofs=[residual(record,manifest)for record in [before,after]]
    left,right=copy.deepcopy(before),copy.deepcopy(after)
    right['result']['apiTrace'][113]['raxBefore']=left['result']['apiTrace'][113]['raxBefore']
    report=strict_prefix(left,right,manifest)
    report['checkedAdditionalCookieResiduals']=proofs
    report['additionalNormalizedFields']=[dict(call=114,field='raxBefore',condition='literal cookie XOR outer RSP equals actual saved stack word')]
    return report
