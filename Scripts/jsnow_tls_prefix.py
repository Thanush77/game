"""Bounded comparison of the established 27,474-record original startup prefix."""
from jsnow_cleanup_prefix import compare as initial_compare
from check_jsnow_tls_slot_api_tail import records


def compare(before,after,manifest):
    assert len(before['apiTrace'])>=27474 and len(after['apiTrace'])>=27474
    a=dict(before,apiTrace=before['apiTrace'][:27300])
    b=dict(after,apiTrace=after['apiTrace'][:27300])
    return dict(all27474PriorAPIRecordsCompared=True,earlier27300Comparison=initial_compare(a,b,manifest),
                next174SignatureComparison=records(before,after,manifest),rawEvidenceModified=False,
                recursiveHistoricalModelsLoaded=False,wholeWindowsOracle=False)
