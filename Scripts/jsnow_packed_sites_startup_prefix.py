"""Retain the audited remaining packed-sites observation through 34,897 calls."""
import check_jsnow_constructor_batch_model as core
from audit_jsnow_packed_sites_api_tail import FIRST, END, COUNTS, STATUS, records
from jsnow_packed_site_startup_prefix import compare as previous_compare

AUDIT = core.BASE / 'packed-sites-api-tail-audited-v1.json'


def compare(before, after, manifest):
    assert len(before['apiTrace']) == END and len(after['apiTrace']) >= END
    assert before['apiTraceTruncated'] is False and after['apiTraceTruncated'] is False
    audit = core.read(AUDIT)
    assert audit['status'] == STATUS and audit['records'] == END - FIRST and audit['functionCounts'] == COUNTS
    core.verify_files(AUDIT.parent, audit)
    assert all(core.sha(core.ROOT / name) == digest for name, digest in audit['inputSHA256'].items())
    prefix = lambda raw, count: dict(raw, apiTrace=raw['apiTrace'][:count])
    prior = previous_compare(prefix(before, FIRST), prefix(after, FIRST), manifest)
    extension = records(prefix(before, END), prefix(after, END), manifest)
    return dict(allPriorAPIRecordsCompared=True, priorAPIRecordsCompared=END, retainedPrefixProof=prior,
                packedSitesExtensionProof=extension, retainedAPITailAuditSHA256=core.sha(AUDIT),
                wholeWindowsOracle=False, newAPITailIndependentlyAudited=False)
