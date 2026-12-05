"""Retain the audited scalar-initializer observation through 35,452 handled calls."""
import check_jsnow_constructor_batch_model as core
from audit_jsnow_scalar_initializer_api_tail import FIRST, END, COUNTS, STATUS, prefix, records
from jsnow_signed_div_memory_startup_prefix import compare as previous_compare

AUDIT = core.BASE / 'scalar-initializer-api-tail-audited-v1.json'


def compare(before, after, manifest):
    assert len(before['apiTrace']) == END and len(after['apiTrace']) >= END
    assert before['apiTraceTruncated'] is False and after['apiTraceTruncated'] is False
    audit = core.read(AUDIT)
    assert audit['status'] == STATUS and audit['records'] == END - FIRST and audit['functionCounts'] == COUNTS
    assert audit['firstNewRecord'] == FIRST + 1 and audit['retainedPrefixRecords'] == END
    core.verify_files(AUDIT.parent, audit)
    assert all(core.sha(core.ROOT / name) == digest for name, digest in audit['inputSHA256'].items())
    prior = previous_compare(prefix(before, FIRST), prefix(after, FIRST), manifest)
    extension = records(prefix(before, END), prefix(after, END), manifest)
    return dict(allPriorAPIRecordsCompared=True, priorAPIRecordsCompared=END,
                retainedPrefixProof=prior, scalarInitializerExtensionProof=extension,
                retainedAPITailAuditSHA256=core.sha(AUDIT), wholeWindowsOracle=False,
                newAPITailIndependentlyAudited=False)
