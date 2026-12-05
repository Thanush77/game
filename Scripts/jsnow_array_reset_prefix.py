"""Bounded comparison of the established 27,666-record original startup prefix."""
from jsnow_word_mask_prefix import compare as initial_compare
from check_jsnow_array_reset_api_tail import records

def compare(before,after,manifest):
    assert len(before['apiTrace'])>=27666 and len(after['apiTrace'])>=27666
    a=dict(before,apiTrace=before['apiTrace'][:27652])
    b=dict(after,apiTrace=after['apiTrace'][:27652])
    return dict(all27666PriorAPIRecordsCompared=True,earlier27652Comparison=initial_compare(a,b,manifest),
                next14SignatureComparison=records(before,after,manifest),rawEvidenceModified=False,
                recursiveHistoricalModelsLoaded=False,wholeWindowsOracle=False)
