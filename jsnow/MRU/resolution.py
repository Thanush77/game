"""First bounded Mathematical Resolution Unit: exact constant-division search.

Search/proof happens offline. This is original deterministic synthesis logic
using the external local Z3 solver, not a trained AI or a universal processor.
Native runtime guards independently validate the admitted representation.
"""
import hashlib
import json
import time

PROFILE = 'u32-unsigned-remainder-then-left-shift/1'
MASK = (1 << 32)-1


def canonical(value): return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def identity(value): return hashlib.sha256(canonical(value)).hexdigest()


def native_guard(divisor, magic, shift):
    if not (type(divisor) is int and type(magic) is int and type(shift) is int and
            1 <= divisor <= MASK and 1 <= magic <= MASK and 32 <= shift <= 63):
        return False
    b = 1 << shift
    if magic != (b-1)//divisor+1 or magic*MASK > (1 << 64)-1:
        return False
    # For x=d*q+r, the multiplication is exact if its excess cannot move
    # even r=d-1 across the next quotient boundary. This is sufficient,
    # conservative, and cheap to check without trusting a remote proof flag.
    excess = magic*divisor-b
    return 0 <= excess and excess*MASK < b


def verify(divisor, magic, shift, timeout_ms=2000):
    import z3
    if not (type(divisor) is int and 1 <= divisor <= MASK and type(magic) is int and
            1 <= magic <= MASK and type(shift) is int and 32 <= shift <= 63 and
            type(timeout_ms) is int and 1 <= timeout_ms <= 10000):
        raise ValueError('MRU proof profile')
    x, q = z3.Ints('input_u32 quotient')
    b = 1 << shift
    solver = z3.Solver(); solver.set(timeout=timeout_ms, rlimit=100000)
    solver.add(x >= 0, x <= MASK, q >= 0, magic*x >= b*q, magic*x < b*(q+1),
               z3.Or(divisor*q > x, x >= divisor*(q+1)))
    begin = time.monotonic_ns(); result = solver.check()
    record = dict(divisor=divisor, magic=magic, shift=shift, solverResult=str(result),
                  solverVersion=z3.get_version_string(), elapsedNS=time.monotonic_ns()-begin,
                  query=solver.to_smt2(), nativeGuardAccepted=native_guard(divisor, magic, shift),
                  solverModel='unbounded integers describing exact unsigned 32x32-to-64 multiplication and floor shift')
    if result == z3.sat:
        sample = solver.model()[x].as_long()
        record['counterexample'] = dict(input=sample, expectedQuotient=sample//divisor,
                                       candidateQuotient=(sample*magic) >> shift)
    elif result == z3.unknown:
        record['reasonUnknown'] = solver.reason_unknown()
    record['admitted'] = result == z3.unsat and record['nativeGuardAccepted']
    return record


def discover(workload, timeout_ms=2000):
    if (workload.get('schema') != 'jsnow.mru-workload/1' or workload.get('profile') != PROFILE or
        type(workload.get('divisor')) is not int or not 1 <= workload['divisor'] <= MASK or
        type(workload.get('postShift')) is not int or not 0 <= workload['postShift'] <= 31):
        raise ValueError('Unsupported MRU workload')
    attempts = []
    for shift in range(32, 64):
        magic = ((1 << shift)-1)//workload['divisor']+1
        if magic > MASK: break
        proof = verify(workload['divisor'], magic, shift, timeout_ms)
        attempts.append(proof)
        if proof['admitted']:
            plan = dict(abi=1, operation=1, divisor=workload['divisor'],
                        postShift=workload['postShift'], magic=magic, shift=shift)
            theorem = dict(profile=PROFILE, domain='all uint32 values', plan=plan,
                           obligation='floor(magic*x/2^shift)=floor(x/divisor); exact u64 product; u32 remainder and post-shift',
                           physicalProcessingRequired=True, wholeGameQualified=False)
            return dict(status='VERIFIED_REPRESENTATION_CANDIDATE_NOT_PERFORMANCE_ADMISSION',
                        plan=plan, attempts=attempts, theorem=theorem, knowledgeIdentity=identity(theorem),
                        proofQuerySHA256=hashlib.sha256(proof['query'].encode()).hexdigest(),
                        applicationBinding=identity(workload), phoneRuntimeEnabled=False)
    return dict(status='NO_ADMITTED_REPRESENTATION_USE_ORIGINAL_PATH', attempts=attempts,
                phoneRuntimeEnabled=False)


def specialized_source(discovery):
    """Emit a known-constant native candidate; no runtime solver or JIT."""
    p=discovery['plan']
    if (discovery['status']!='VERIFIED_REPRESENTATION_CANDIDATE_NOT_PERFORMANCE_ADMISSION' or
        not native_guard(p['divisor'],p['magic'],p['shift']) or not 0<=p['postShift']<=31):
        raise ValueError('MRU static code admission')
    return '''#include <stddef.h>
#include <stdint.h>
/* Internal trusted-buffer kernel, not the checked public data-plan API. */
void jn_mru_specialized(const uint32_t *input,size_t count,uint32_t *output) {
    for(size_t i=0;i<count;++i) {
        const uint32_t x=input[i];
        const uint32_t q=(uint32_t)(((uint64_t)x*MAGICu)>>SHIFTu);
        output[i]=(x-q*DIVISORu)<<POSTu;
    }
}
'''.replace('MAGIC',str(p['magic'])).replace('SHIFT',str(p['shift'])).replace('DIVISOR',str(p['divisor'])).replace('POST',str(p['postShift']))


def synthesize_high_word_shape(discovery):
    """A second, solver-checked whole-expression representation for this region.

    After native assembly exposed extra 64-bit shuffles/multiplies, split the
    high product into its even part and half. No approximate floating math.
    """
    import z3
    p=discovery['plan']
    if (p['divisor'],p['postShift'],p['magic'],p['shift'])!=(3,1,2863311531,33):
        raise ValueError('High-word synthesis profile')
    x,h=z3.BitVecs('input_u32 product_high_u32',32)
    q=z3.LShR(h,1)
    original=(x-q*3)<<1
    alternative=(x-((h&z3.BitVecVal(0xfffffffe,32))+z3.LShR(h,1)))<<1
    solver=z3.Solver();solver.set(timeout=2000,rlimit=100000);solver.add(original!=alternative)
    result=solver.check()
    proof=dict(result=str(result),query=solver.to_smt2(),domain='all uint32 x and high product words',
               obligation='preserve wrapped remainder-then-shift expression; quotient multiplier proof remains required')
    if result!=z3.unsat:raise ValueError('High-word shape not verified')
    source='''#include <stddef.h>
#include <stdint.h>
void jn_mru_high_word(const uint32_t *input,size_t count,uint32_t *output) {
    for(size_t i=0;i<count;++i) {
        const uint32_t x=input[i];
        const uint32_t high=(uint32_t)(((uint64_t)x*2863311531u)>>32u);
        output[i]=(x-((high&0xfffffffeu)+(high>>1u)))<<1u;
    }
}
'''
    return source,proof
