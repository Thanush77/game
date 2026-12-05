#!/usr/bin/env python3
"""Compare the old prefix and the exact default-locale query being enabled."""
import copy
from compare_jsnow_stack_text_startup import compare_prefix as prior_prefix

def compare_prefix(before,after,manifest):
    assert after['explicitOwnerNlsProfile']=={'user':'en-US','system':'en-US'}
    assert after['previousOwnerNlsConfigured']is False
    left=copy.deepcopy(before)
    old=left['result']['apiTrace'].pop()
    assert old['call']==131 and old['ip']=='0x14181b87d' and old['function']=='LCMapStringEx'
    assert old['arguments']==['0x0','0x100','0x7000f630','0x100']
    assert old['handled']==0 and old['raxAfter']=='0x0'
    new=after['result']['apiTrace'][130]
    assert new['handled']==1 and new['raxAfter']=='0x100'
    assert new['lastErrorBefore']==new['lastErrorAfter']==0
    assert {k:v for k,v in old.items()if k not in {'handled','raxAfter'}}=={
        k:v for k,v in new.items()if k not in {'handled','raxAfter'}}
    proof=prior_prefix(left,after,manifest)
    return dict(**proof,configuredDefaultQueryIdentityMatched=True,
        explicitLocaleInputChanged=True,previousDeclinedBackendRecord=old,
        currentConfiguredBackendRecord=new)
