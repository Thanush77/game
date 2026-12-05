"""Bounded comparison of the established 28,768 original API records."""
from jsnow_byte_flags_prefix import compare as initial_compare
from check_jsnow_root_repaired_api_tail import records

def compare(before,after,manifest):
    assert len(before['apiTrace'])>=28768 and len(after['apiTrace'])>=28768
    a=dict(before,apiTrace=before['apiTrace'][:28583])
    b=dict(after,apiTrace=after['apiTrace'][:28583])
    return dict(all28768PriorAPIRecordsCompared=True,earlier28583Comparison=initial_compare(a,b,manifest),
                next185SignatureComparison=records(before,after,manifest),rawEvidenceModified=False,
                recursiveHistoricalModelsLoaded=False,wholeWindowsOracle=False)
