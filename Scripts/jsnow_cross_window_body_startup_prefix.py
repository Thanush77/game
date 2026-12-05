"""Retain the audited cross-window-body observation through 36,426 handled calls.

Only the root-executed fresh audit at AUDIT grants historical tail coverage.
This comparator still checks the actual later run; it is not a gameplay oracle.
"""
import check_jsnow_constructor_batch_model as core
from audit_jsnow_cross_window_body_api_tail import FIRST, END, COUNTS, STATUS, prefix, records
from jsnow_stack_transfer_startup_prefix import compare as previous_compare

AUDIT = core.BASE / 'cross-window-body-api-tail-audited-v1.json'


def compare(before, after, manifest):
    assert len(before['apiTrace']) == END and len(after['apiTrace']) >= END
    assert before['apiTraceTruncated'] is False and after['apiTraceTruncated'] is False
    audit = core.read(AUDIT)
    assert audit['status'] == STATUS and audit['records'] == END - FIRST and audit['functionCounts'] == COUNTS
    assert audit['firstNewRecord'] == FIRST + 1 and audit['retainedPrefixRecords'] == END
    assert audit['eightInheritedExtensionsUnchanged']
    assert audit['ordinaryCallContinuationsAddedOnly'] == [0x140aa301c, 0x140aa3031]
    assert audit['historicalLocalRetPolicyUnchangedWithIndependentOrdinaryReturnGrowth']
    core.verify_files(AUDIT.parent, audit)
    assert all(core.sha(core.ROOT / name) == digest for name, digest in audit['inputSHA256'].items())
    prior = previous_compare(prefix(before, FIRST), prefix(after, FIRST), manifest)
    extension = records(prefix(before, END), prefix(after, END), manifest)
    return dict(allPriorAPIRecordsCompared=True, priorAPIRecordsCompared=END,
                retainedPrefixProof=prior, crossWindowBodyExtensionProof=extension,
                retainedAPITailAuditSHA256=core.sha(AUDIT), wholeWindowsOracle=False,
                newAPITailIndependentlyAudited=False)
