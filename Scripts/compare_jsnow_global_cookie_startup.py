#!/usr/bin/env python3
"""Condition startup residuals on the observed global, without assuming retired frame lifetimes.

GetLastError call114 takes no arguments. Its RAX input is still checked: GTA's
literal prologue computes cookie XOR RSP and stores the same word on the stack.
The clock-derived cookie is checked against the independently read global when
available. Terminal stack words are not assumed to retain returned frames. Older
observations without a global still require their specific captured-frame proof.
Only RAX inputs proved from literal prologues are conditioned; API parameters,
results, unrelated state and original byte/execute guards stay checked.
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
    outer_available=0<=index<=len(raw)-8
    witness={}
    if 'textCookieWitnessesAtStop' in result:
        cell=next(c for c in result['textCookieWitnessesAtStop']if c['address']=='0x141e7d680')
        assert cell['readable'] and cell['bytes']==8 and len(cell['hex'])==16
        actual_global=int.from_bytes(bytes.fromhex(cell['hex']),'little')
        assert actual_global==cookie
        witness=dict(witnessKind='actualGlobalAndIndependentArithmetic',capturedGlobalWordMatches=True,
            terminalStackSlotLifetimeNotAssumed=True)
    elif outer_available:
        assert int.from_bytes(raw[index:index+8],'little')==expected
        witness=dict(witnessKind='outerCapturedWord',capturedStackWordMatches=True)
    else:
        # This exact deeper stop no longer samples the outer saved cookie. Bind
        # the same global to the worker's captured RBP cookie and return chain.
        assert result['status']==9 and result['missingFunction']=='MultiByteToWideChar'
        assert result['resumeAddress']=='0x14181e102'
        code=[(0x14181e0a4,'4055'),(0x14181e0a6,'4154'),(0x14181e0a8,'4155'),
            (0x14181e0aa,'4156'),(0x14181e0ac,'4157'),(0x14181e0ae,'4883ec40'),
            (0x14181e0b2,'488d6c2430'),(0x14181e0c3,'488b05b6f56500'),
            (0x14181e0ca,'4833c5'),(0x14181e0cd,'48894500'),
            (0x14181e260,'e83ffeffff'),(0x14181e102,'ff15ec630b00')]
        for address,encoding in code:
            op=manifest['operations'][str(address-0x140000000)]
            assert op['bytes']==op['guardExpectedBytes']==encoding
        outer_load=manifest['operations'][str(0x1810552)]
        inner_load=manifest['operations'][str(0x181e0c3)]
        assert 0x141810552+7+outer_load['displacement']==0x14181e0c3+7+inner_load['displacement']==0x141e7d680
        registers=[int(v,16)for v in result['sliceSamples'][-1]['registers']]
        rsp,rbp=registers[4],registers[5]
        assert rsp==0x7000f808 and rbp==rsp+8+0x30==0x7000f840
        def word(address):
            offset=address-int(memory['address'],16)
            assert 0<=offset<=len(raw)-8
            return int.from_bytes(raw[offset:offset+8],'little')
        assert word(rsp)==0x14181e108
        entry_rsp=rsp+8+0x40+5*8
        assert entry_rsp==0x7000f878 and word(entry_rsp)==0x14181e265
        assert word(rbp)==cookie^rbp==registers[0]
        witness=dict(witnessKind='exactNestedConversionFrame',outerSavedWordAvailable=False,
            nestedSavedWordMatches=True,nestedWordAddress=hex(rbp),nestedWord=hex(word(rbp)),
            apiReturnToken=hex(word(rsp)),workerReturnToken=hex(word(entry_rsp)),
            nestedLiteralInstructionCount=len(code),capturedStackWordMatches=True)
    return dict(call=114,ip=call['ip'],cookie=hex(cookie),outerRsp=hex(outer_rsp),
        stackAddress=hex(outer_rsp+0x38),expectedRaxBefore=hex(expected),
        **witness,rawRaxIsNotAnApiParameter=True,
        stackDerivationLiteralInstructionCount=len(prologues))


def compare_prefix(before,after,manifest):
    proofs=[residual(record,manifest)for record in [before,after]]
    left,right=copy.deepcopy(before),copy.deepcopy(after)
    right['result']['apiTrace'][113]['raxBefore']=left['result']['apiTrace'][113]['raxBefore']
    if len(before['result']['apiTrace'])>=119:
        extra=[]
        for record in [before,after]:
            result=record['result'];call=result['apiTrace'][118]
            assert call['call']==119 and call['ip']=='0x141810076' and call['function']=='GetCPInfo'
            assert call['arguments'][:2]==['0x4e4','0x7000f940'] and call['handled']==1 and call['raxAfter']=='0x1'
            for address,encoding in [(0x141810040,'48895c2410'),(0x141810045,'48897c2418'),
                (0x14181004a,'55'),(0x14181004b,'488dac2480fbffff'),(0x141810053,'4881ec80050000'),
                (0x14181005a,'488b051fd66600'),(0x141810061,'4833c4'),(0x141810064,'48898570040000'),
                (0x141810076,'ff1580400c00')]:
                op=manifest['operations'][str(address-0x140000000)]
                assert op['bytes']==op['guardExpectedBytes']==encoding
            op=manifest['operations'][str(0x181005a)]
            assert 0x14181005a+7+op['displacement']==0x141e7d680
            rsp=int(call['stackPointer'],16)+8;assert rsp==0x7000f8f0
            cookie=int(lookup_prefix(record,manifest['operations'])['cookie'],16)
            assert int(call['raxBefore'],16)==cookie^rsp
            if 'textCookieWitnessesAtStop' in result:
                # This metadata frame has returned by later CRT work. Its
                # stack slot may now contain ordinary shadow-space arguments.
                # Bind the literal load/XOR to the independent clock-derived
                # cookie AND the actually read global, not retired stack data.
                cell=next(c for c in result['textCookieWitnessesAtStop']if c['address']=='0x141e7d680')
                assert cell['readable'] and cell['bytes']==8 and len(cell['hex'])==16
                actual_global=int.from_bytes(bytes.fromhex(cell['hex']),'little')
                assert actual_global==cookie
                saved=actual_global^rsp
            else:
                memory=result['finalCodeObservation']['stackMemory'];raw=bytes.fromhex(memory['hex'])
                i=0x7000f840-int(memory['address'],16);assert memory['readable'] and 0<=i<=len(raw)-8
                # Prior run's distinct nested frame binds the same global.
                saved=int.from_bytes(raw[i:i+8],'little')^0x7000f840^rsp
            assert saved==cookie^rsp
            extra.append(dict(call=119,cookie=hex(cookie),rsp=hex(rsp),checkedRaxBefore=call['raxBefore']))
        right['result']['apiTrace'][118]['raxBefore']=left['result']['apiTrace'][118]['raxBefore']
    else:extra=[]
    if len(before['result']['apiTrace'])>=123:
        conversion_residuals=[]
        for record in [before,after]:
            call=record['result']['apiTrace'][122]
            assert call['call']==123 and call['function']=='MultiByteToWideChar' and call['ip']=='0x14181e102'
            assert call['arguments']==['0x4e4','0x1','0x7000f960','0x100']
            assert call['handled']==1 and call['raxAfter']=='0x100'
            for address,encoding in [(0x14181e0ae,'4883ec40'),(0x14181e0b2,'488d6c2430'),
                (0x14181e0c3,'488b05b6f56500'),(0x14181e0ca,'4833c5'),(0x14181e0cd,'48894500'),
                (0x14181e102,'ff15ec630b00')]:
                op=manifest['operations'][str(address-0x140000000)]
                assert op['bytes']==op['guardExpectedBytes']==encoding
            rbp=int(call['stackPointer'],16)+8+0x30;assert rbp==0x7000f840
            cookie=int(lookup_prefix(record,manifest['operations'])['cookie'],16)
            assert int(call['raxBefore'],16)==cookie^rbp
            conversion_residuals.append(dict(call=123,cookie=hex(cookie),workerRbp=hex(rbp),checkedRaxBefore=call['raxBefore'],rawRaxIsNotAnApiParameter=True))
        right['result']['apiTrace'][122]['raxBefore']=left['result']['apiTrace'][122]['raxBefore']
    else:conversion_residuals=[]
    report=strict_prefix(left,right,manifest)
    report['checkedAdditionalCookieResiduals']=proofs
    report['checkedMetadataCookieResiduals']=extra
    report['checkedConversionCookieResiduals']=conversion_residuals
    report['additionalNormalizedFields']=[dict(call=114,field='raxBefore',condition='literal prologue; independent cookie and actual global when available; no retired frame lifetime assumption')]
    if extra:report['additionalNormalizedFields'].append(dict(call=119,field='raxBefore',condition='literal metadata prologue; independently derived cookie matches actual global; retired frame not used'))
    if conversion_residuals:report['additionalNormalizedFields'].append(dict(call=123,field='raxBefore',condition='literal worker cookie XOR derived frame RBP; actual captured global verified'))
    return report
