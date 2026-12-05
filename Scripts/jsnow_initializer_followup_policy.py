"""Four-million-unit diagnostic policy; no guest or runtime semantics change."""
from pathlib import Path
import hashlib
import json

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
BUILD=BASE/'gta-object-reset-startup-v1'
PRIOR=BASE/'gta-initializer-startup-v1'


def read(p):return json.loads(Path(p).read_bytes())


def sha(p):
    with Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()


def header(source):
    assert source.count('followup>2000000')==1
    source=source.replace('followup>2000000','followup>4000000')
    needle='    return quota;\n}\nstatic inline int jn_rng_window_checkpoint'
    extra=('    if(quota && s->anchor_hit && units>=s->anchor_units && units-s->anchor_units<2000000) {\n'
        '        uint64_t remaining=2000000-(units-s->anchor_units);if(remaining<quota)quota=(unsigned)remaining;\n'
        '    }\n')
    assert source.count(needle)==1;source=source.replace(needle,extra+needle)
    needle='units-s->anchor_units==1000000;'
    assert source.count(needle)==1
    return source.replace(needle,'(units-s->anchor_units==1000000 || units-s->anchor_units==2000000);')


def harness(source):
    assert source.count('value>2000000')==1
    assert source.count('#include "PreparedStartupRngWindow.h"')==1
    return source.replace('value>2000000','value>4000000')
