"""Retain audited scalar-object startup through 36,719 handled calls.

The separately root-run audit grants historical coverage. Every later original
run must still compare this full typed prefix; no gameplay oracle is claimed.
"""
import check_jsnow_constructor_batch_model as core
from audit_jsnow_scalar_object_api_tail import FIRST, END, COUNTS, STATUS, prefix, records
from jsnow_sqrt_body_startup_prefix import compare as previous_compare

AUDIT = core.BASE / 'scalar-object-api-tail-audited-v1.json'


def compare(before, after, manifest):
    assert len(before['apiTrace']) == END and len(after['apiTrace']) >= END
    assert before['apiTraceTruncated'] is False and after['apiTraceTruncated'] is False
    audit = core.read(AUDIT)
    assert audit['status'] == STATUS and audit['records'] == END-FIRST and audit['functionCounts'] == COUNTS
    assert audit['firstNewRecord'] == FIRST+1 and audit['retainedPrefixRecords'] == END
    assert audit['nineInheritedExtensionsUnchanged'] and audit['qualifiedExtensionCount'] == 9
    assert audit['ordinaryReturnCatalogByteIdentical'] and audit['historicalLocalRetPolicyUnchanged']
    assert audit['offlineWindowProfileQualifiedSeparately'] and audit['offlineWindowProfileIsNotRuntimeAdmission']
    assert audit['onlyQualifiedPreparePECompilerSourceDelta'] and audit['unchangedCompiledRuntimeAndExecutionBoundsBound']
    assert audit['actualResizePayloadCaptured'] is audit['copiedPayloadQualified'] is False
    core.verify_files(AUDIT.parent,audit)
    assert all(core.sha(core.ROOT/name) == digest for name,digest in audit['inputSHA256'].items())
    prior = previous_compare(prefix(before,FIRST),prefix(after,FIRST),manifest)
    extension = records(prefix(before,END),prefix(after,END),manifest)
    return dict(allPriorAPIRecordsCompared=True,priorAPIRecordsCompared=END,
        retainedPrefixProof=prior,scalarObjectExtensionProof=extension,
        retainedAPITailAuditSHA256=core.sha(AUDIT),wholeWindowsOracle=False,newAPITailIndependentlyAudited=False)
