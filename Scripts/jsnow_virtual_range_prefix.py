"""Bounded comparison of the established 29,585 original handled API records."""
from jsnow_object_page_prefix import compare as initial_compare
from check_jsnow_virtual_range_api_tail import records


def compare(before, after, manifest):
    assert len(before['apiTrace']) >= 29585 and len(after['apiTrace']) >= 29585
    a = dict(before, apiTrace=before['apiTrace'][:29244])
    b = dict(after, apiTrace=after['apiTrace'][:29244])
    return dict(all29585PriorAPIRecordsCompared=True,
                earlier29244Comparison=initial_compare(a, b, manifest),
                next341SignatureComparison=records(before, after, manifest),
                rawEvidenceModified=False, recursiveHistoricalModelsLoaded=False,
                wholeWindowsOracle=False)
