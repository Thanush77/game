"""Bounded comparison of the established 28,583-record original startup prefix."""
from jsnow_object_clear_prefix import compare as initial_compare
from check_jsnow_byte_flags_api_tail import records

def compare(before,after,manifest):
    assert len(before['apiTrace'])>=28583 and len(after['apiTrace'])>=28583
    a=dict(before,apiTrace=before['apiTrace'][:28121])
    b=dict(after,apiTrace=after['apiTrace'][:28121])
    return dict(all28583PriorAPIRecordsCompared=True,earlier28121Comparison=initial_compare(a,b,manifest),
                next462SignatureComparison=records(before,after,manifest),rawEvidenceModified=False,
                recursiveHistoricalModelsLoaded=False,wholeWindowsOracle=False)
