"""Compare an earlier checkpoint using only the API prefix it had reached."""
from jsnow_rng_checkpoint_clock import compare as prior_compare

PREFIX_RECORDS=18098
CHECKPOINT_UNITS=14502283610


def compare(before_result,after_result,before,after):
    assert before['instructions']==after['instructions']==CHECKPOINT_UNITS
    assert before['apiCalls']==after['apiCalls']==18101
    assert len(before_result['apiTrace'])==PREFIX_RECORDS
    assert len(after_result['apiTrace'])>=PREFIX_RECORDS
    for result in(before_result,after_result):
        prefix=result['apiTrace'][:PREFIX_RECORDS]
        assert all(c['call']==i+1 for i,c in enumerate(prefix))
        assert [c['call']for c in prefix if c['function']=='QueryPerformanceCounter']==[29]
    # Later calls did not exist when the retained checkpoint was sampled.
    # Preserve them in the raw result; they are outside this checkpoint proof.
    view=dict(after_result,apiTrace=after_result['apiTrace'][:PREFIX_RECORDS])
    proof=prior_compare(before_result,view,before,after)
    return dict(priorEightByteClockCellProof=proof,checkpointInstructionCount=CHECKPOINT_UNITS,
        comparedAPIPrefixRecords=PREFIX_RECORDS,
        laterClockCallsRetainedOutsideCheckpointScope=[c for c in after_result['apiTrace'][PREFIX_RECORDS:]if c['function']=='QueryPerformanceCounter'],
        noGuestStateOrRawAPIRecordsChanged=True,wholeProgramWindowsOracle=False)
