#!/usr/bin/env python3
"""Compare the reached reverse call without masking any other API difference."""
import copy
from compare_jsnow_stack_text_startup import compare_prefix as prior_prefix
def compare_prefix(before,after,manifest):
    assert before['explicitOwnerNlsProfile']==after['explicitOwnerNlsProfile']=={'user':'en-US','system':'en-US'}
    left=copy.deepcopy(before);old=left['result']['apiTrace'].pop()
    assert old['call']==133 and old['ip']=='0x141812b38' and old['function']=='WideCharToMultiByte'
    assert old['handled']==0 and old['arguments']==['0x4e4','0x0','0x7000f420','0x100']
    new=after['result']['apiTrace'][132]
    assert new['handled']==1 and new['raxAfter']=='0x100'
    assert new['lastErrorBefore']==new['lastErrorAfter']==0
    assert {k:v for k,v in old.items()if k not in {'handled','raxAfter'}}=={
        k:v for k,v in new.items()if k not in {'handled','raxAfter'}}
    proof=prior_prefix(left,after,manifest)
    return dict(**proof,reachedReverseCallIdentityMatched=True,
        previousDeclinedBackendRecord=old,currentSupportedBackendRecord=new)
