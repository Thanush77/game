"""Exact, read-only evidence requests for the initializer decision chain.

These observations happen after execution has stopped. They do not prepare,
execute, repair or return results from the missing original helper.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
BUILD = BASE / 'gta-object-reset-startup-v1'
PRIOR = BASE / 'gta-initializer-dependencies-startup-v1'
ANALYSIS = BASE / 'initializer-dependency-investigation-v1.json'
REQUESTS = ((0x1377000, 4096), (0x1378000, 4096), (0x2c53a78, 8),
            (0x1fcf800, 512), (0x2038b80, 256))
TOTAL = 2 * sum(n for _, n in REQUESTS)


def read(path): return json.loads(Path(path).read_bytes())


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def plan():
    return dict(reachedAddress='0x140d9f92c', copiesEach=2,
                requests=[dict(rva=a, bytes=n) for a, n in REQUESTS],
                totalRequestedBytes=TOTAL, executeOrChangeGuestState=False,
                preparedEntryRootsChanged=False, gameResultsInvented=False,
                priorReceiptSHA256=sha(PRIOR/'receipt.json'),
                investigationSHA256=sha(ANALYSIS))


def plan_sha():
    return hashlib.sha256((json.dumps(plan(), sort_keys=True)+'\n').encode()).hexdigest()


def addition():
    entries = ','.join('{UINT64_C(%d),%d}' % (0x140000000+a, n) for a, n in REQUESTS)
    return r'''    /* Initializer decision dependencies: checked reads after execution has stopped. */
    {
        const JNConstructorRead reads[5]={ENTRIES};
        JNTerminalImageObservation first[5],second[5];int admitted[5][2];
        for(unsigned i=0;i<5;i++)admitted[i][0]=jn_terminal_image_capture(observer->cpu,reads[i].address,reads[i].bytes,&first[i]);
        for(unsigned i=0;i<5;i++)admitted[i][1]=jn_terminal_image_capture(observer->cpu,reads[i].address,reads[i].bytes,&second[i]);
        printf(",\"initializerDecisionDependenciesAtStop\":{\"planSHA256\":\"PLAN_SHA\",\"requestCount\":10,\"requestedBytes\":TOTAL_BYTES,\"ranges\":[");
        for(unsigned i=0;i<5;i++) {
            int matched=admitted[i][0] && admitted[i][1] && first[i].readable && second[i].readable &&
                !memcmp(&first[i],&second[i],sizeof(first[i]));
            printf("%s{\"firstAdmitted\":%s,\"secondAdmitted\":%s,\"matchedReadableCopies\":%s,\"first\":",
                i ? ",":"",admitted[i][0] ? "true":"false",admitted[i][1] ? "true":"false",matched ? "true":"false");
            jn_terminal_image_print(&first[i]);printf(",\"second\":");jn_terminal_image_print(&second[i]);putchar('}');
        }
        printf("]}");
    }
'''.replace('ENTRIES', entries).replace('PLAN_SHA', plan_sha()).replace('TOTAL_BYTES', str(TOTAL))


def derive(source):
    marker = '    /* Read-only code-band intake after execution and all earlier observations. */\n'
    assert source.count(marker) == 1 and 'initializerDecisionDependenciesAtStop' not in source
    return source.replace(marker, addition()+marker)


def validate(value, *, require_readable=True):
    assert value['planSHA256'] == plan_sha()
    assert value['requestCount'] == 10 and value['requestedBytes'] == TOTAL
    assert len(value['ranges']) == len(REQUESTS)
    matches = []
    for (at, size), row in zip(REQUESTS, value['ranges'], strict=True):
        for key in ('first', 'second'):
            window = row[key]
            assert int(window['address'], 16) == 0x140000000+at
            assert window['bytes'] == size and type(window['readable']) is bool
            assert len(bytes.fromhex(window['hex'])) == (size if window['readable'] else 0)
        for key in ('firstAdmitted', 'secondAdmitted', 'matchedReadableCopies'):
            assert type(row[key]) is bool
        matched = (row['firstAdmitted'] and row['secondAdmitted'] and
                   row['first']['readable'] and row['second']['readable'] and row['first'] == row['second'])
        assert row['matchedReadableCopies'] is matched
        assert (not row['first']['readable'] or row['firstAdmitted'])
        assert (not row['second']['readable'] or row['secondAdmitted'])
        if require_readable: assert matched, hex(at)
        matches.append(matched)
    return matches
