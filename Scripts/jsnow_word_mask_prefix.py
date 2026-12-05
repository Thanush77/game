"""Bounded comparison of the established 27,652-record original startup prefix."""
from jsnow_tls_prefix import compare as initial_compare
from check_jsnow_word_mask_api_tail import records

def compare(before,after,manifest):
    assert len(before['apiTrace'])>=27652 and len(after['apiTrace'])>=27652
    a=dict(before,apiTrace=before['apiTrace'][:27474])
    b=dict(after,apiTrace=after['apiTrace'][:27474])
    return dict(all27652PriorAPIRecordsCompared=True,earlier27474Comparison=initial_compare(a,b,manifest),
                next178SignatureComparison=records(before,after,manifest),rawEvidenceModified=False,
                recursiveHistoricalModelsLoaded=False,wholeWindowsOracle=False)
