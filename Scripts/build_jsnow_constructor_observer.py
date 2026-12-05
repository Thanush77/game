"""Append qualified read-only intake inside the existing terminal state checks."""
import hashlib
import json


def derive(source, plan, plan_sha256):
    requests = plan['captureRequests']
    assert len(requests) == plan['proposedReadOnlyCaptureRequests'] == 116
    assert sum(request['bytes'] for request in requests) == plan['proposedReadOnlyCaptureBytes'] == 475136
    assert len(plan_sha256) == 64 and all(c in '0123456789abcdef' for c in plan_sha256)
    assert all(request['bytes'] == 4096 for request in requests)
    include = '#include "sources/Tests/PreparedTerminalImageObservation.h"'
    assert source.count(include) == 1
    source = source.replace(include, include + '\n#include "sources/Tests/PreparedConstructorIntake.h"')
    marker = r'    printf(",\"virtualMemoryAtStop\":{\"observedAllocations\":[");'
    assert source.count(marker) == 1
    entries = ','.join('{UINT64_C(%d),4096}' % int(request['address'], 16) for request in requests)
    extra = ('    {\n        const JNConstructorRead constructor_reads[116]={' + entries + '};\n'
             '        if(!jn_constructor_intake_print(observer->cpu,constructor_reads,116))return 14;\n'
             '    }\n')
    source = source.replace(marker, extra + marker)
    final = r'    printf(",\"prefixTargetReached\":%s'
    assert source.count(final) == 1
    # The existing final full CPU/result/snapshot comparison occurs before
    # this marker, so a complete JSON result cannot claim preservation early.
    preservation = (r'    printf(",\"constructorIntakeCPUResultAndSnapshotUnchanged\":true,'
                    r'\"constructorIntakePlanSHA256\":\"' + plan_sha256 + r'\"");' + '\n')
    source = source.replace(final, preservation + final)
    assert source.count(extra) == source.count(preservation) == 1
    return source
