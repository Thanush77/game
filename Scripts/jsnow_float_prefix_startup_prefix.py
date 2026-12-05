"""Retain the audited original prefix through 34,043 handled API records.

The semaphore row keeps its four real arguments and history-derived handle.
No events are removed, renumbered, projected or synthesized.
"""
import check_jsnow_constructor_batch_model as core
from audit_jsnow_float_prefix_api_tail import FIRST, END, COUNTS, STATUS, validate, records
from jsnow_stack_handoff_startup_prefix import compare as previous_compare

AUDIT = core.BASE / 'float-prefix-api-tail-audited-v2.json'


def compare(before, after, manifest):
    assert len(before['apiTrace']) == END and len(after['apiTrace']) >= END
    assert before['apiTraceTruncated'] is False and after['apiTraceTruncated'] is False
    audit = core.read(AUDIT)
    assert audit['status'] == STATUS and audit['records'] == END - FIRST and audit['functionCounts'] == COUNTS
    core.verify_files(AUDIT.parent, audit)
    prefix = lambda raw, count: dict(raw, apiTrace=raw['apiTrace'][:count])
    previous = previous_compare(prefix(before, FIRST), prefix(after, FIRST), manifest)
    extension = records(prefix(before, END), prefix(after, END), manifest)
    return dict(allPriorAPIRecordsCompared=True, priorAPIRecordsCompared=END,
                retainedPrefixProof=previous, floatPrefixExtensionProof=extension,
                retainedAPITailAuditSHA256=core.sha(AUDIT), wholeWindowsOracle=False,
                newAPITailIndependentlyAudited=False)
