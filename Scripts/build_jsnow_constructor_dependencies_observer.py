"""Append two existing-policy read batches inside the prior observer's checks."""


def addition(plan):
    batches = plan['batches']
    assert len(batches) == 2
    assert sum(len(batch) for batch in batches) == plan['requestCount'] == 191
    assert sum(r['bytes'] for batch in batches for r in batch) == plan['requestedBytes'] == 776800
    assert all(1 <= len(batch) <= 128 and sum(r['bytes'] for r in batch) <= 524288 for batch in batches)
    lines = [r'    printf(",\"constructorDependencyIntakeAtStop\":{\"requestCount\":191,\"requestedBytes\":776800,\"batches\":[");']
    for number, batch in enumerate(batches):
        entries = ','.join('{UINT64_C(%d),%d}' % (int(r['address'], 16), r['bytes']) for r in batch)
        lines.extend(['    {', '        const JNConstructorRead dependency_reads[%d]={%s};' % (len(batch), entries),
            '        printf("%s{\\\"batch\\\":%d");' % (',' if number else '', number),
            '        if(!jn_constructor_intake_print(observer->cpu,dependency_reads,%d))return 14;' % len(batch),
            '        putchar(\'}\');', '    }'])
    lines += ['    printf("]}");']
    return '\n'.join(lines) + '\n'


def derive(source, plan, plan_sha256):
    assert len(plan_sha256) == 64 and all(c in '0123456789abcdef' for c in plan_sha256)
    marker = r'    printf(",\"virtualMemoryAtStop\":{\"observedAllocations\":[");'
    assert source.count(marker) == 1
    source = source.replace(marker, addition(plan) + marker)
    final = r'    printf(",\"prefixTargetReached\":%s'
    assert source.count(final) == 1
    preservation = (r'    printf(",\"constructorDependencyIntakeCPUResultAndSnapshotUnchanged\":true,'
                    r'\"constructorDependencyIntakePlanSHA256\":\"' + plan_sha256 + r'\"");' + '\n')
    return source.replace(final, preservation + final)
