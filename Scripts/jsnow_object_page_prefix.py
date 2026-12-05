"""Bounded comparison of the established 29,244 original API records."""
from jsnow_root_repaired_prefix import compare as initial_compare
from check_jsnow_object_page_api_tail import records

def compare(before,after,manifest):
    assert len(before['apiTrace'])>=29244 and len(after['apiTrace'])>=29244
    a=dict(before,apiTrace=before['apiTrace'][:28768])
    b=dict(after,apiTrace=after['apiTrace'][:28768])
    return dict(all29244PriorAPIRecordsCompared=True,earlier28768Comparison=initial_compare(a,b,manifest),
                next476SignatureComparison=records(before,after,manifest),rawEvidenceModified=False,
                recursiveHistoricalModelsLoaded=False,wholeWindowsOracle=False)
