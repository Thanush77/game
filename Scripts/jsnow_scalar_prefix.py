"""Bounded comparison of the established 27,034-record original startup prefix."""
from jsnow_same_stop_trace import compare as initial_compare
from check_jsnow_scalar_setting_api_tail import records


def compare(before,after,manifest):
    assert len(before['apiTrace'])>=27034 and len(after['apiTrace'])>=27034
    a=dict(before,apiTrace=before['apiTrace'][:27027])
    b=dict(after,apiTrace=after['apiTrace'][:27027])
    return dict(all27034PriorAPIRecordsCompared=True,earlier27027Comparison=initial_compare(a,b),
                nextSevenSignatureComparison=records(before,after,manifest),rawEvidenceModified=False,
                recursiveHistoricalModelsLoaded=False,wholeWindowsOracle=False)
