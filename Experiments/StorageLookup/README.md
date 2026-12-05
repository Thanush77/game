# Storage-assisted computation experiment

Completed on the Mac on 2026-10-17. This tests whether reusable results can
replace a small amount of computation. It is not an engine running inside
Telegram, an iPhone benchmark, or a GTA test. Nothing was uploaded; no server,
account, app, game file or iPhone was changed.

## Result

Latest evidence: `Reports/local/storage-lookup-20261017/v3/`.
The authored workload converts 524,288 RGBA8 pixels from sRGB to linear RGB,
preserving normalized alpha. The complete single-channel table is 1,024 bytes.

| Mac operation | Median milliseconds per pass | Observation |
| --- | ---: | --- |
| CPU direct float calculation, clang -O3 | 29.332 | Scalar powf-based reference implementation |
| CPU lookup | 1.183 | 24.79x faster than that implementation |
| GPU strict direct calculation | 5.034 | Host encode/submit/wait included |
| GPU direct calculation with fast math | 1.746 | Lower measured median than lookup |
| GPU lookup | 2.341 | No demonstrated advantage over optimized direct calculation |
| GPU hardware sRGB texture conversion | 1.672 | Lower precision; close to optimized direct timing |
| CPU addition | 0.250 | Cheap negative control |
| CPU addition through a 128 KiB table | 0.495 | Slower than addition |

GPU: Intel UHD Graphics 617. Nine timed samples per variant, rotating order,
preallocated resources, output consumed and checked against a double reference.
Full samples and their variation are retained. Fast-math and lookup sample
ranges overlap, so the median ordering alone is not a statistically established
win. These are warm operation timings; do not convert them to game FPS,
compare them to an iPhone, or infer CPU/GPU
offload gains. This CPU baseline is not a claim of the fastest available CPU
implementation. Graphics applications may already use hardware sRGB conversion.

CPU table/direct outputs matched bitwise on this Mac, with maximum absolute
error 1.87e-7 against the double reference. GPU fast math error was 3.60e-7;
hardware texture conversion error was 0.001148. The latter is admitted only
with an explicit relaxed precision contract. Neither bitwise cross-device
equivalence nor arbitrary floating-point input behavior was tested.

## Selector and storage cost

`plan.py` selects within each measured CPU/GPU workload. Its conservative warm
selection rule requires a >=10% median improvement and separated observed ranges
before changing an eligible baseline. This is a policy, not a statistical
significance test. Precision and table-memory limits can exclude a candidate.

The measured result selects CPU lookup, GPU fast-math direct calculation, and
direct addition. The GPU default is valid only for this finite eight-bit input
domain and the declared error threshold. It is not a general fast-math policy
for Windows games.

Local table generation took **0.018 ms** (one observation); warm local filesystem
read plus SHA-256 took **0.094 ms** median. Even local reloading cost more than
generating this particular table. The planner also models a hypothetical download
of table + manifest with assumed latency 20/80/200 ms and bandwidth 1/10 Mbps.
It assumes one round trip and excludes protocol, retries and authentication.
The resulting **21.13–211.30 ms** transfer costs are assumptions, not Telegram
measurements. Downloading this table never wins over generating it locally under
these assumptions. It may eventually amortize against repeated unoptimized direct
calculation; that is a different, weaker comparison.

Warm GPU ranking excludes compilation and initial data/resource creation.
All four pipelines together took 1,188.372 ms to create; individual pipeline
costs are unknown. Table GPU buffer creation was 0.062 ms; texture upload was
3.049 ms. Initial common input/output resource creation was not timed. This
experiment cannot predict app cold startup, network service performance, energy,
thermals, or GTA loading.

## The 10x target

An operation-level 24.79x improvement does not make the engine 24.79x faster.
With this speedup, about **93.8% of original execution time** would have to be
in replaceable work to achieve a 10x total speedup, even before adding overhead
(Amdahl's law). That fraction has not been measured in HALLOW or GTA. There is
no comparison with an iPhone 17 Pro Max and no evidence of a 10x engine gain.

The calculation still runs on the Mac CPU/GPU. Stored code or tables do not
execute themselves. A future phone implementation of this method would still
use its CPU/GPU. This experiment provides no transition to a display-only phone
without another processor executing the game.

Next useful engineering gate: identify an actual HALLOW hot function with a
bounded reusable input domain, determine its share of total work, then compare
existing optimized computation against validated local precomputation on the
iPhone. A Telegram download is worth testing only if reuse saves more than local
generation plus transfer/validation costs. Claude retains the phone/build lane;
this experiment does not install or integrate anything into HALLOW.

## Reproduce

No extra packages or services. Respect the repository's single-build/device
ownership rules. Keep the original evidence directory; use a new output folder.

```sh
mkdir -p /tmp/hallow-lookup
xcrun clang -O3 -fobjc-arc -Wno-deprecated-declarations -framework Foundation -framework Metal Experiments/StorageLookup/lookup.m -o /tmp/hallow-lookup/lookup
/tmp/hallow-lookup/lookup /tmp/hallow-lookup > /tmp/hallow-lookup/result.json
python3 Experiments/StorageLookup/plan.py /tmp/hallow-lookup > /tmp/hallow-lookup/decision.json
python3 -m unittest discover -s Experiments/StorageLookup -p test_plan.py -v
```

Seven focused planner tests passed: serialized-table validation, wrong formats,
corruption, altered contents with a recomputed hash, nonfinite values, precision
and memory gating, noisy timing decisions, transfer units, amortization and
claim boundaries. They do not establish game compatibility or performance.
SHA-256 detects content changes; it does not authenticate a remote publisher.
The tests refer to the preserved v3 evidence in this repository.
