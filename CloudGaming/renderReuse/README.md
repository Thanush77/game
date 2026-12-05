# HALLOW rendering-reuse experiment

This is the first implemented component of the 28 October 2026 experiment plan:
reuse an unchanged, fully tracked graphics result while preserving a correct
original execution path. It runs on an actual development Mac GPU. It is not a
Telegram execution service, a PC graphics driver, a replacement CPU, a universal
AAA runtime, or a demonstrated 100x GPU speedup.

## Measured result

Final run: `Reports/local/hallow-render-reuse-20261028/resident-v2/receipt.json`.

- 24 portable C++ controls pass under AddressSanitizer/UndefinedBehaviorSanitizer.
- Independent 2,500-step mutation sequence: 640,000 compared bytes, zero output
  mismatches, with 2,041 hit decisions, 340 misses and 119 bypasses.
- Intel UHD Graphics 617: 96 paired baseline/optimized changing final frames;
  88,473,600 bytes compared exactly, zero mismatches in valid-dependency runs.
- Three paired 480-frame-per-mode timing trials: GPU service time decreases
  67.09–75.75%; mean synchronous frame service decreases 57.08–68.55%.
  p95 and p99 wall time decrease in all three trials. Raw samples are retained;
  Python independently recomputes the producer's statistics.
- The real-GPU negative control deliberately omits one input-write notification.
  The oracle detects 688,354 differing bytes; broad invalidation restores exact
  output. This expected negative result is separate from valid-path mismatches.

The fixture deliberately has an expensive background with reusable intervals
and an always-changing foreground. These figures are evidence for this boundary
and workload only. They do not predict GTA hit rate, quality, phone energy, live
FPS, or Telegram execution. Timings exclude game CPU logic, media encoding,
networking and the iPhone display. First-trial/warm-state effects are visible;
three short trials are not an endurance or power study.

## Source map

| File | Purpose |
|---|---|
| `RenderReuse.h/.cpp` | Portable single-owner resource/view generations, exact binary state keys, conservative admission, pending completion validation and bounded LRU output ownership. |
| `reuse_tests.cpp` | Invalidations, side-effect rejection, bounds, stale/foreign/replayed completions, allocation padding, lifetime/reset and independent differential mutation controls. |
| `reuse_metal_probe.mm` | Real full-target integer rendering, changing composition, copy-restoration and resident-binding adapters, byte comparison, deliberate missing-write detection/repair and raw paired timings. |
| `Scripts/test_hallow_render_reuse.py` | Sequential compiler/sanitizer/GPU runner, build-lane checks, source-bound receipts and independent statistic verification. No network/account/device operation. |

## Adapter contract

The prototype does **not** automatically intercept D3D commands or infer arbitrary
shader dependencies. A future PC adapter must implement and qualify that work.
The authored Metal adapter explicitly supplies complete dependencies for its
restricted known shader. Claiming the proof bits without full coverage is unsafe;
the negative experiment demonstrates that concretely.

1. Register each backing resource once and all alias views against that backing.
   Observe writes through every alias, including GPU writes. This first version
   invalidates the entire backing on any known write. Unknown write scope calls
   `unknownWrite()`. Overlapping heaps/imported aliases require tracking or bypass.
2. Supply exact relevant driver/compiler/shader, bindings, draw arguments,
   constants, format/sampling and pipeline-state bytes. All required proof flags
   are necessary. The cache compares complete keys, not a digest alone.
3. Limit eligible work to deterministic complete output overwrites with tracked
   effects. Queries, predication, UAV/atomic effects, depth/stencil, blending,
   stream output, initial-target reads and unknown operations bypass in v1.
   Input/output backing aliases bypass even if an adapter thinks regions differ.
4. Execute all bypasses normally and notify the destination write. On a miss,
   execute normally. On a hit, restore a private immutable cached result or, when
   the adapter owns all relevant bindings, substitute that resident result.
5. Wait for successful GPU completion and call `finish` before publishing results
   to any externally observable consumer. A rejected completion requires fresh
   original execution; do not publish stale output and repair afterward. The
   probe's composition/readback batch is private and discarded if finish rejects.
   Abandon failed/cancelled work; never cache an unfinished texture.
6. Cached output allocations stay immutable. The resident adapter uses three
   preallocated textures, at most two cache entries, and weak leases so a live
   cached texture cannot be overwritten. GPU use completes before lease release.
   This substitution is not automatically safe for arbitrary PC resource views.
7. Report logical output bytes and immutable allocation cost separately.
   Admission charges driver-reported texture allocation including padding.
   Entry budgets exclude keys, caller-held outputs, pipeline/input/final surfaces
   and in-flight GPU references; those require separate whole-executor accounting.
   Pending engine work is independently capped at eight; this adapter has one
   synchronous frame in flight. Unknown allocation cost is not admitted.
8. Calls are restricted to the engine's owner thread. A device/session reset
   drops tracked identities and pending work. IDs are not recycled within it.

The core's hit count records decisions; a stale completion can still reject.
GPU restoration/binding counts record the tested adapter's completed path.
No resource-generation scheme proves the correctness of an incomplete adapter.

## Reproduce

On a Mac with working Metal and installed Xcode command-line tools, from the
repository/package root, use a fresh output directory:

```sh
python3 Scripts/test_hallow_render_reuse.py --output Reports/local/reuse-reproduction --resident
```

This builds/runs the sanitizer controls, then compiles/runs the Metal probe.
The probe initializes AppKit's normal application graphics context and can
enumerate Metal devices; it opens no window and captures no screen or account.
It writes only the specified new output and the local build-lane ledger.

Omit `--resident` to qualify the copy-restoration adapter. Do not compare two
separate runs as a controlled direct proof that resident binding is faster than
copy restoration; each run's paired result compares against its own baseline.
The optional `--core-receipt` accepts an unchanged passing source-bound control
receipt to reuse controls, not to re-label a failed GPU run as passed.

Require `PASS_LOCAL_REUSE_COMPONENTS_ONLY`, zero valid-path mismatches, a detected
negative-control difference and exact repair. Performance may vary or regress on
other hardware/workloads; the runner records reductions without assuming a win.
It never converts microbenchmark service time into a game-FPS claim.

## Evidence and next integration

Read `Reports/local/hallow-render-reuse-20261028/RESULTS.md` for trial values,
initial runner fixes and limitations. Keep the old failed/incomplete receipts as
history; the current source binding is the successful `resident-v2` receipt.

Next meaningful graphics integration needs a qualified original PC API/runtime
and dynamic game trace, followed by shader/resource coverage and pre-encode image
comparison. The Telegram-only allocation remains unavailable; storing this source
package in Telegram would establish storage, not permission or capacity to run it.
The protected installed HALLOW app, games, account and saves were not modified.
The connected iPhone was confirmed available but did not execute this workload.

The established prior art is recorded in the consolidated research plan;
no world-first, patentability or universal performance claim is made.
[Apple's completed-command GPU timing API](https://developer.apple.com/documentation/metal/mtlcommandbuffer/gpustarttime)
documents the timestamp method used by the probe.
