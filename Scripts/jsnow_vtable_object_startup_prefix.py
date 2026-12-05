"""Retain the 37,562 handled records before the unimplemented Bink dispatch.

Every later original run must compare this full typed prefix. The final failed
Bink dispatch is evidence in the audit, not an implementation or handled call.
"""
import check_jsnow_constructor_batch_model as core
from audit_jsnow_vtable_object_api_tail import FIRST, END, COUNTS, STATUS, prefix, records
from jsnow_scalar_object_startup_prefix import compare as previous_compare

AUDIT = core.BASE / 'vtable-object-api-tail-audited-v1.json'


def compare(before, after, manifest):
    assert len(before['apiTrace']) == END and len(after['apiTrace']) >= END
    assert before['apiTraceTruncated'] is False and after['apiTraceTruncated'] is False
    audit = core.read(AUDIT)
    assert audit['status'] == STATUS and audit['records'] == END-FIRST and audit['functionCounts'] == COUNTS
    assert audit['firstNewRecord'] == FIRST+1 and audit['retainedPrefixRecords'] == END
    assert audit['newHandledRecords'] == 843 and audit['newDispatchAttempts'] == 844
    assert audit['finalUnhandledDispatches'] == 1 and audit['binkImplemented'] is False
    assert audit['unhandledFinalImport']['handledRecordAbsent'] and not audit['unhandledFinalImport']['implemented']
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
        retainedPrefixProof=prior,vtableObjectExtensionProof=extension,
        retainedAPITailAuditSHA256=core.sha(AUDIT),wholeWindowsOracle=False,newAPITailIndependentlyAudited=False)
