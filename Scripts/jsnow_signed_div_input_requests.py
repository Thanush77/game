"""Add one exact stopped-IDIV operand candidate to the frozen image-read plan.

This plans a permitted title-image read; it reads no guest data, resumes no
guest, guesses no divisor and grants no permission. Existing checked runtime
reader, 32 requests, 4096 bytes/range and both-copy limits remain authoritative.
"""
import copy
import hashlib
import json
from pathlib import Path

import jsnow_startup_input_requests as startup
import jsnow_post_stop_requests as retained

ROOT = Path(__file__).resolve().parents[1]
PC, FORM = 0x14096240f, bytes.fromhex('f77b24')
STARTUP_SHA256 = 'aadebc614bc3ab51bd5e53bc9bbcff6afd0fed75789af40e5104b68a4e8003c1'
RETAINED_SHA256 = '5b578c85f458f5c15e7f84b62d3891a47442b969843795ef7f76b4bc11bdbc26'
SCHEMA = 'jsnow.bounded-local-post-stop-signed-div-input/1'


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def _sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _sources():
    if _sha(ROOT/'Scripts/jsnow_startup_input_requests.py') != STARTUP_SHA256:
        raise ValueError('frozen-startup-planner-source-mismatch')
    if _sha(ROOT/'Scripts/jsnow_post_stop_requests.py') != RETAINED_SHA256:
        raise ValueError('frozen-post-stop-planner-source-mismatch')


def _extend(raw, prior):
    """Pure small extension seam, also checked using owned request envelopes.

    The public entry always obtains `prior` from the unchanged startup planner.
    No dependency injection or synthetic envelope is used by that public path.
    """
    _sources()
    if not isinstance(raw, dict) or not isinstance(prior, dict):
        raise ValueError('main-result-and-retained-plan-required')
    if (prior.get('requestLimit') != retained.MAX_REQUESTS or
        prior.get('rangeLimit') != retained.MAX_RANGE or
        prior.get('bothCopiesByteLimit') != retained.MAX_BOTH_COPY_BYTES):
        raise ValueError('retained-request-profile-mismatch')
    if raw.get('stopAddress') != raw.get('resumeAddress'):
        raise ValueError('actual-stop-resume-mismatch')
    stop = retained._address(raw.get('resumeAddress'))
    if retained._address(prior.get('actualStop')) != stop:
        raise ValueError('retained-plan-stop-mismatch')
    samples = raw.get('sliceSamples')
    if not isinstance(samples, list) or not samples or not isinstance(samples[-1], dict):
        raise ValueError('same-final-state-required')
    final = samples[-1]
    if retained._address(final.get('ip')) != stop:
        raise ValueError('same-final-stop-mismatch')
    registers = final.get('registers')
    if not isinstance(registers, list) or len(registers) != 16:
        raise ValueError('same-final-registers-required')
    registers = [retained._address(value) for value in registers]
    requests = prior.get('requests')
    charged = retained.validate_requests(requests)
    if prior.get('bothCopiesBytesRequested') != charged:
        raise ValueError('retained-request-charge-mismatch')
    result = copy.deepcopy(prior)
    prefix = copy.deepcopy(requests)
    candidate = dict(source=PC, instructionBytes=FORM.hex(), baseRegister='RBX',
        displacement=36, operandWidthBytes=4, actualDivisor=None,
        actualDivisorInferred=False, runtimeReaderAuthoritative=True,
        classification='same-final-known-memory-operand-candidate-not-read')
    added = 0
    if stop != PC:
        candidate['omitted'] = 'not-known-exact-stop'
    else:
        spans = retained._paired_spans(raw)
        if retained._captured(spans, PC, len(FORM)) != FORM:
            candidate['omitted'] = 'exact-paired-instruction-unavailable'
        else:
            address = (registers[3]+36) & 0xffffffffffffffff
            candidate.update(baseValue=registers[3], address=address,
                sameFinalRegisterState=True, exactPairedInstruction=True)
            if not retained._in_image(address, 4):
                candidate['omitted'] = 'operand-outside-title-image'
            elif len(retained._captured(spans, address, 4)) == 4:
                candidate['omitted'] = 'paired-operand-range-already-captured'
            elif any(max(address, item['address']) < min(address+4, item['address']+item['bytes']) for item in requests):
                candidate['omitted'] = 'operand-overlaps-retained-request'
            elif len(requests) >= retained.MAX_REQUESTS:
                candidate['omitted'] = 'bounded-request-quota'
            elif charged+8 > retained.MAX_BOTH_COPY_BYTES:
                candidate['omitted'] = 'bounded-both-copy-byte-quota'
            else:
                result['requests'].append(dict(address=address, bytes=4,
                    reason='exact stopped IDIV [RBX+36] operand candidate; value not read or inferred'))
                candidate['requestIndex'] = len(prefix);added = 4
    result.update(schema=SCHEMA, sourceSHA256=_sha(Path(__file__)),
        startupPlannerSHA256=STARTUP_SHA256, retainedPlannerSHA256=RETAINED_SHA256,
        retainedPlanSHA256=hashlib.sha256(encoded(prior)).hexdigest(),
        retainedRequestsUnchanged=True, retainedRequestCount=len(prefix),
        signedDivisionInputCandidate=candidate, extraInputBytesRequested=added,
        bothCopiesBytesRequested=retained.validate_requests(result['requests']),
        actualDivisorInferred=False, originalGuestResumed=False,
        newRuntimePermissionsGranted=False, bytesAcquired=False)
    if result['requests'][:len(prefix)] != prefix:
        raise ValueError('retained-request-prefix-changed')
    if len(result['requests']) != len(prefix)+(1 if added else 0):
        raise ValueError('unexpected-extra-requests')
    return result


def plan(raw):
    _sources()
    return _extend(raw, startup.plan(raw))
