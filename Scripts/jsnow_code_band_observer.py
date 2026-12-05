"""Derive one strictly post-stop, read-only observation insertion."""
import hashlib

HEADER='#include "sources/Tests/PreparedConstructorIntake.h"\n'
MARK='    printf(",\\\"constructorIntakeCPUResultAndSnapshotUnchanged\\\":true,'
INSERT='''    /* Read-only code-band intake after execution and all earlier observations. */
    if(!jn_code_band_print(observer->cpu,last.ip))return 14;
    if(memcmp(&before_cpu,observer->cpu,sizeof(before_cpu)) || memcmp(&before_result,&result,sizeof(result)) ||
       !jn_prepared_session_inspect(session,&after_snapshot) || memcmp(&before_snapshot,&after_snapshot,sizeof(before_snapshot)))return 14;
    printf(",\\\"postStopCodeBandCPUResultAndSnapshotUnchanged\\\":true");

'''


def derive(source):
    assert source.count(HEADER)==source.count(MARK)==1
    assert 'PreparedCodeBandObservation.h' not in source and 'postStopCodeBand' not in source
    result=source.replace(HEADER,HEADER+'#include "sources/Tests/PreparedCodeBandObservation.h"\n',1)
    result=result.replace(MARK,INSERT+MARK,1)
    assert result.replace(INSERT,'',1).replace('#include "sources/Tests/PreparedCodeBandObservation.h"\n','',1)==source
    return result


def digest(source):return hashlib.sha256(source.encode()).hexdigest()
