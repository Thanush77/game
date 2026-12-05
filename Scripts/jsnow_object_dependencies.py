"""Read-only post-stop evidence for the actual 0x14019f2a4 wrapper."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
BUILD = BASE / 'gta-object-reset-startup-v1'
PRIOR = BASE / 'gta-object-reset-startup-v2-awake-retry'
PLAN = BASE / 'object-reset-next-dependency-plan-v1.json'


def sha(path):
    with Path(path).open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256')
    return digest.hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def load_plan():
    plan = read(PLAN)
    assert [(r['rva'], r['bytes']) for r in plan['requests']] == [
        (0x1d4000, 4096), (0x1304000, 4096), (0x19c4e98, 4),
        (0x19c4e78, 4), (0x2c528b0, 40)]
    assert plan['copiesEach'] == 2 and plan['totalRequestedBytes'] == 16480
    assert not plan['executeOrChangeGuestState'] and not plan['preparedEntryRootsChanged']
    assert plan['captureReceiptSHA256'] == sha(PRIOR / 'receipt.json')
    return plan


def addition(plan, plan_sha):
    """Use the existing checked image reader; never admit replacement bytes."""
    assert len(plan['requests']) == 5 and len(plan_sha) == 64
    entries = ','.join('{UINT64_C(%d),%d}' % (0x140000000 + r['rva'], r['bytes'])
                       for r in plan['requests'])
    return r'''    /* Exact next-wrapper inputs, read only after the guest stops. */
    {
        const JNConstructorRead next_reads[5]={ENTRIES};
        JNTerminalImageObservation first[5],second[5];int admitted[5][2];
        for(unsigned i=0;i<5;i++)admitted[i][0]=jn_terminal_image_capture(observer->cpu,next_reads[i].address,next_reads[i].bytes,&first[i]);
        for(unsigned i=0;i<5;i++)admitted[i][1]=jn_terminal_image_capture(observer->cpu,next_reads[i].address,next_reads[i].bytes,&second[i]);
        printf(",\"objectResetDependenciesAtStop\":{\"planSHA256\":\"PLAN_SHA\",\"requestCount\":10,\"requestedBytes\":16480,\"ranges\":[");
        for(unsigned i=0;i<5;i++) {
            int matched=admitted[i][0] && admitted[i][1] && first[i].readable && second[i].readable &&
                !memcmp(&first[i],&second[i],sizeof(first[i]));
            printf("%s{\"firstAdmitted\":%s,\"secondAdmitted\":%s,\"matchedReadableCopies\":%s,\"first\":",
                i ? ",":"",admitted[i][0] ? "true":"false",admitted[i][1] ? "true":"false",matched ? "true":"false");
            jn_terminal_image_print(&first[i]);printf(",\"second\":");jn_terminal_image_print(&second[i]);putchar('}');
        }
        printf("]}");
    }
'''.replace('ENTRIES', entries).replace('PLAN_SHA', plan_sha)


def derive(source, plan, plan_sha):
    marker = '    /* Read-only code-band intake after execution and all earlier observations. */\n'
    assert source.count(marker) == 1
    # The existing complete CPU/result/snapshot check immediately follows the
    # code-band read, covering this addition as well as all earlier captures.
    return source.replace(marker, addition(plan, plan_sha) + marker)


def validate_capture(value, plan, plan_sha, *, require_readable=True):
    assert value['planSHA256'] == plan_sha
    assert value['requestCount'] == 10 and value['requestedBytes'] == 16480
    assert len(value['ranges']) == 5
    readable = []
    for request, item in zip(plan['requests'], value['ranges'], strict=True):
        for which in ('first', 'second'):
            window = item[which]
            assert int(window['address'], 16) == 0x140000000 + request['rva']
            assert window['bytes'] == request['bytes']
            assert len(bytes.fromhex(window['hex'])) == (request['bytes'] if window['readable'] else 0)
        matched = (item['firstAdmitted'] and item['secondAdmitted'] and
                   item['first']['readable'] and item['second']['readable'] and item['first'] == item['second'])
        assert item['matchedReadableCopies'] is bool(matched)
        if require_readable:
            assert matched, hex(request['rva'])
        readable.append(bool(matched))
    return readable
