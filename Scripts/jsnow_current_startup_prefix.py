"""Extend the sealed prefix only through the independently audited fifteen APIs.

Historical validators and their source hashes remain unchanged. This compares
the retained prefix of two observations, not an expected future game sequence.
"""
import jsnow_retained_startup_prefix as retained
from audit_jsnow_known_api_tail import model
import check_jsnow_constructor_batch_model as core

FIRST, END = 33406, 33421
AUDIT = core.BASE/'observed-field-clear-api-tail-audit-v1.json'


def compare(before, after, manifest):
    assert len(before['apiTrace']) == END and len(after['apiTrace']) >= END
    assert before['apiTraceTruncated'] is False and after['apiTraceTruncated'] is False
    proof = core.read(AUDIT)
    core.verify_files(AUDIT.parent, proof)
    assert proof['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert proof['records'] == END-FIRST == sum(proof['functionCounts'].values())
    prefix = lambda raw, count: dict(raw, apiTrace=raw['apiTrace'][:count])
    previous = retained.compare(prefix(before, FIRST), prefix(after, FIRST), manifest)
    _, check = model(FIRST, proof['functionCounts'])
    tail = check(prefix(before, END), prefix(after, END), manifest)
    return dict(allPriorAPIRecordsCompared=True, priorAPIRecordsCompared=END,
                retainedPrefixProof=previous, lastFifteenTypedComparison=tail,
                retainedTailAuditSHA256=core.sha(AUDIT),
                newAPITailIndependentlyAudited=False, wholeWindowsOracle=False)
