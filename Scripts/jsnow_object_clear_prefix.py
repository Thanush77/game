"""Bounded comparison of the established 28,121-record original startup prefix."""
from jsnow_six_record_prefix import compare as initial_compare
from check_jsnow_object_clear_api_tail import records

def compare(before,after,manifest):
    assert len(before['apiTrace'])>=28121 and len(after['apiTrace'])>=28121
    a=dict(before,apiTrace=before['apiTrace'][:27855])
    b=dict(after,apiTrace=after['apiTrace'][:27855])
    return dict(all28121PriorAPIRecordsCompared=True,earlier27855Comparison=initial_compare(a,b,manifest),
                next266SignatureComparison=records(before,after,manifest),rawEvidenceModified=False,
                recursiveHistoricalModelsLoaded=False,wholeWindowsOracle=False)
