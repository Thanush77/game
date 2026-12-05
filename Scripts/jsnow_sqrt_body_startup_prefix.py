"""Retain the audited SQRTPS observation through 36,580 handled calls.

Only the root-executed fresh audit at AUDIT grants historical tail coverage.
This comparator still checks the actual later run; it is not a gameplay oracle.
"""
import check_jsnow_constructor_batch_model as core
from audit_jsnow_sqrt_body_api_tail import FIRST, END, COUNTS, STATUS, prefix, records
from jsnow_cross_window_body_startup_prefix import compare as previous_compare

AUDIT = core.BASE / 'sqrt-body-api-tail-audited-v1.json'


def compare(before, after, manifest):
    assert len(before['apiTrace']) == END and len(after['apiTrace']) >= END
    assert before['apiTraceTruncated'] is False and after['apiTraceTruncated'] is False
    audit = core.read(AUDIT)
    assert audit['status'] == STATUS and audit['records'] == END - FIRST and audit['functionCounts'] == COUNTS
    assert audit['firstNewRecord'] == FIRST + 1 and audit['retainedPrefixRecords'] == END
    assert audit['eightInheritedExtensionsUnchanged']
    assert audit['newCapturedSqrtExtensionBound'] and audit['qualifiedExtensionCount'] == 9
    assert audit['ordinaryReturnCatalogByteIdentical'] and audit['historicalLocalRetPolicyUnchanged']
    assert audit['observableMovingResizeContractReused']
    assert audit['actualResizePayloadCaptured'] is audit['copiedPayloadQualified'] is False
    core.verify_files(AUDIT.parent, audit)
    assert all(core.sha(core.ROOT / name) == digest for name, digest in audit['inputSHA256'].items())
    prior = previous_compare(prefix(before, FIRST), prefix(after, FIRST), manifest)
    extension = records(prefix(before, END), prefix(after, END), manifest)
    return dict(allPriorAPIRecordsCompared=True, priorAPIRecordsCompared=END,
                retainedPrefixProof=prior, sqrtBodyExtensionProof=extension,
                retainedAPITailAuditSHA256=core.sha(AUDIT), wholeWindowsOracle=False,
                newAPITailIndependentlyAudited=False)
