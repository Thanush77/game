"""Reuse the already established, typed original-startup prefix comparisons.

This keeps the existing exact API/clock rules. It does not treat a new trace as
an expected Windows sequence or validate an unobserved future API contract.
"""
import types
from pathlib import Path
import check_jsnow_constructor_batch_model as core
from replay_jsnow_initializer_followup import compare_prefix
from check_jsnow_initializer_followup_api_tail import records as compare253
from check_jsnow_field_reset_api_tail import records as compare56
from check_jsnow_record_array_api_tail import records as compare593
from check_jsnow_empty_format_api_tail import records as compare180
from check_jsnow_leap_year_api_tail import records as compare585
from audit_jsnow_known_api_tail import model
import check_jsnow_object16_api_tail as objects

BASE,ROOT,read,sha=core.BASE,core.ROOT,core.read,core.sha


def compare(a,b,manifest):
    """Compare the retained 33,406 records, not a new unqualified tail."""
    assert len(a['apiTrace'])==33406 and len(b['apiTrace'])>=33406
    prefix=lambda raw,count:dict(raw,apiTrace=raw['apiTrace'][:count])
    proofs={}
    proofs['earlier29654']=compare_prefix(a,b,manifest)
    for name,count,check in (('next253',29907,compare253),('next56',29963,compare56),
                             ('next593',30556,compare593),('next180',31864,compare180),
                             ('next585',32506,compare585)):
        proofs[name]=check(prefix(a,count),prefix(b,count),manifest)
    known=(
        (30556,30563,'header-initializer-api-tail-qualified-v1.json',False),
        (30563,30877,'gta-extended-header-reconciled-v1/receipt.json',True),
        (30877,31267,'settings-tail-api-tail-qualified-v1.json',False),
        (31267,31684,'word-initializer-api-tail-qualified-v1.json',False),
        (31864,31867,'conditional-lock-api-tail-qualified-v1.json',False),
        (31867,31871,'hash-insert-api-tail-qualified-v1.json',False),
        (31871,31873,'conditional-unlock-api-tail-qualified-v1.json',False),
        (31873,31921,'hash-lookup-api-tail-qualified-v1.json',False),
        (32506,32919,'object16-api-tail-qualified-v1.json',False),
        (32919,33103,'owner-buffers-api-tail-qualified-v1.json',False),
        (33103,33105,'type-factory-api-tail-qualified-v1.json',False),
        (33105,33406,'owner-link-api-tail-qualified-v1.json',False))
    for first,count,name,nested in known:
        proof=read(BASE/name)
        counts=proof['knownTailProof']['functionCounts']if nested else proof['functionCounts']
        assert sum(counts.values())==count-first
        _,check=model(first,counts)
        proofs[str(first)+'-'+str(count)]=check(prefix(a,count),prefix(b,count),manifest)
        if first in (32506,32919):
            environment=dict(objects.__dict__,FIRST=first)
            validate=types.FunctionType(objects.check.__code__,environment)
            assert validate(prefix(a,count),manifest,counts)==validate(prefix(b,count),manifest,counts)
    return dict(allPriorAPIRecordsCompared=True,priorAPIRecordsCompared=33406,proofs=proofs,
                newAPITailIndependentlyAudited=False)
