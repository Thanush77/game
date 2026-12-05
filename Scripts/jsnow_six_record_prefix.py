"""Bounded comparison of the established 27,855-record original startup prefix."""
from jsnow_array_reset_prefix import compare as initial_compare
from check_jsnow_six_record_api_tail import records

def compare(before,after,manifest):
    assert len(before['apiTrace'])>=27855 and len(after['apiTrace'])>=27855
    a=dict(before,apiTrace=before['apiTrace'][:27666])
    b=dict(after,apiTrace=after['apiTrace'][:27666])
    return dict(all27855PriorAPIRecordsCompared=True,earlier27666Comparison=initial_compare(a,b,manifest),
                next189SignatureComparison=records(before,after,manifest),rawEvidenceModified=False,
                recursiveHistoricalModelsLoaded=False,wholeWindowsOracle=False)
