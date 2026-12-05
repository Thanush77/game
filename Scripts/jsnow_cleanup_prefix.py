"""Bounded comparison of the established 27,300-record original startup prefix."""
from jsnow_scalar_prefix import compare as initial_compare
from check_jsnow_cleanup_wrapper_api_tail import records


def compare(before,after,manifest):
    assert len(before['apiTrace'])>=27300 and len(after['apiTrace'])>=27300
    a=dict(before,apiTrace=before['apiTrace'][:27034])
    b=dict(after,apiTrace=after['apiTrace'][:27034])
    return dict(all27300PriorAPIRecordsCompared=True,earlier27034Comparison=initial_compare(a,b,manifest),
                next266SignatureComparison=records(before,after,manifest),rawEvidenceModified=False,
                recursiveHistoricalModelsLoaded=False,wholeWindowsOracle=False)
