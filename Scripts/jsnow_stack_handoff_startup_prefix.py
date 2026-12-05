"""Typed retained prefix through the actual stack-handoff continuation.

Counts identify the saved trace, not a prescribed future game sequence.
"""
from audit_jsnow_known_api_tail import check,model
import check_jsnow_constructor_batch_model as core
from jsnow_registry_startup_prefix import compare as previous_compare
FIRST,END=33446,33770
COUNTS=dict(EnterCriticalSection=48,DecodePointer=90,HeapSize=45,EncodePointer=90,
            LeaveCriticalSection=48,InitializeCriticalSectionAndSpinCount=2,
            QueryPerformanceCounter=1)
AUDIT=core.BASE/'stack-handoff-api-tail-audited-v1.json'

def validate(raw,manifest):
    return check(dict(raw,apiTrace=raw['apiTrace'][:END]),manifest,FIRST,COUNTS)

def compare(before,after,manifest):
    assert len(before['apiTrace'])==END and len(after['apiTrace'])>=END
    prefix=lambda raw,n:dict(raw,apiTrace=raw['apiTrace'][:n])
    retained=previous_compare(prefix(before,FIRST),prefix(after,FIRST),manifest)
    validate(before,manifest);validate(after,manifest)
    _,compared=model(FIRST,COUNTS)
    extension=compared(prefix(before,END),prefix(after,END),manifest)
    return dict(allPriorAPIRecordsCompared=True,priorAPIRecordsCompared=END,
                retainedPrefixProof=retained,stackHandoffExtensionProof=extension,
                wholeWindowsOracle=False,newAPITailIndependentlyAudited=False)
