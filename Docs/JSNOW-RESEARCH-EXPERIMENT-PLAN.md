# JSNOW: experiments for lower-work AAA gameplay

**Later 1 December update:** the new Universal Intelligent Software Processor
brief strengthens sustained acceptance to six hours and specifies CPU below 10%
with separate accelerator/power measurements. Earlier five-hour text below records
the preceding plan. The [first bounded MRU implementation and measurements](JSNOW-MRU.md)
preserve original arithmetic and select the existing compiler path when the new
representations offer no clear benefit. This is not an AAA or phone milestone.

1 December 2026. This is the actionable research supplement to the
[delivery plan](JSNOW-FEASIBILITY-AND-DELIVERY-PLAN.md), not a new performance
claim. The ten-page [Invention PDF](../Experiments/JSNOW%20Engine%20%E2%80%94%20Invention%20Plan.pdf)
and [current GTA gates](JSNOW-GTA-PREPARATION.md#five-remaining-delivery-areas)
were reread. Original gameplay, maximum-setting visual quality, 120-Hz delivery,
very low phone work and five-hour low sustained heat remain the final target.

## Selected approach

Prepare a game's supported code, shaders and immutable data once. During play,
reuse results only while their complete dependencies remain valid. Maintain
fresh world simulation and visibility; update changed shading locally. Keep
temporary working data bounded and permanent packages/saves in Telegram.

The engine runs inside HALLOW on the phone after Mac preparation. Its work,
including guards, caches, misses, reconstruction and transfers, counts toward
the phone budget. This plan adds no paid host or live Mac rendering dependency.
It does not claim an independent source of processing power. The proposed
gain is less necessary work per correct output, not more physical chip power.

CEMS is a useful offline generator/reference for supported kernels. Its tiny
proof neither replaces the actual game's rules nor establishes a faster renderer
than Metal. Choose CEMS-derived CPU kernels, native Metal or ordinary execution
by measured net cost and correctness. Do not replace all graphics with CPU
rasterization merely to report lower GPU activity.

## Research that changes the proposed experiment

- [Amulet, original paper](https://arxiv.org/html/2608.10423v1), sections 3–7:
  layered scene caches retain hidden surfaces and support new views plus
  selective reshading. This is a promising alternative to flat-image warping.
  Its measurements use an RTX 5090 desktop, not an iPhone or GTA. Non-rigid
  characters and highly changing lighting can force per-frame tile updates.
  Its scene representation and transparency handling require fidelity checks;
  they cannot be substituted silently for original game behavior. No author
  speedup is transferred to JSNOW. Our conservative dependency invalidation is
  an additional requirement, not a property already proved by that paper.
- [Decoupled sampling, author project](https://people.csail.mit.edu/jrk/decoupledsampling/):
  shading and visibility need not be sampled at the same rate. Reuse has
  cache, mapping and quality costs; some variations deliberately trade quality.
- [Adapton, author project/paper](https://matthewhammer.org/adapton/):
  demand-driven dependency graphs can avoid recomputation after changes. This
  is useful prior work, not automatic extraction of arbitrary game semantics.
- [Apple shader specialization](https://developer.apple.com/videos/play/wwdc2023/10127/):
  specialize unchanged material parameters and unused feature branches; rebuild
  when those parameters change. An unrelated example's gain is not our gain.
- [Apple tile-based rendering](https://developer.apple.com/documentation/metal/tailor-your-apps-for-apple-gpus-and-tile-based-deferred-rendering):
  reduce intermediate device-memory traffic using suitable tile-local passes.
  Reordering must preserve original attachments, blending, sampling and hazards.
- [Apple execution/distribution rules](https://developer.apple.com/app-store/review/guidelines/),
  2.5.2 and 4.7: emulator download provisions do not alone establish execution of
  arbitrary downloaded ARM64 binaries. Resolve this technical delivery route
  early; do not hide a manual signing/JIT step in the product flow.

These are related mechanisms with prior art. Worldwide novelty or a numerical
success probability is not claimed.

## First experiment completed: inspect actual shader dependencies

Question: can JSNOW automatically identify some invariant work in the existing
original GTA shader inputs, rather than relying only on a hand-written demo?

The new read-only SM4 auditor tracks component-level sources through supported
straight-line arithmetic, partial writes, swizzles and simultaneous source
reads. It follows live outputs and discard effects. Implicit texture sampling
retains texture, sampler, coordinate and derivative-context dependencies.
Dynamic addressing and unsupported control flow remain outside this profile.
No shader code is rewritten or admitted for caching.

The inputs are the **48 existing, byte-verified grass/sky DXBC programs** bound
by `material-draw-inputs-v2/receipt.json`. They are not a representative frame
trace, the complete shader library or authenticated publisher provenance.
No new archive decoding, original-game execution or asset modification occurred.

| Observation | Static result | Meaning |
|---|---:|---|
| Programs analysed within the closed profile | 41 of 48 | Seven retain explicit profile boundaries. |
| Live component-definition nodes | 3,228 | Counts from static dataflow; not executed instructions or weighted GPU work. |
| Depending only on constant-buffer components | 226 | Candidate uniform work, conditional on exact values/other execution conditions. |
| Depending only on literals | 60 | Likely already optimized by an existing compiler; no new saving assumed. |
| Depending on invocation/resource inputs | 2,942 | Their changing dependencies must remain accounted for. |

Of the 226 uniform candidates, 182 use MOV/ADD/MUL, which overlap operations in
the tiny CEMS arithmetic profile. **That is not a translation or execution
match:** these inputs are DXBC; CEMS currently accepts a much narrower SPIR-V
interface. Some remaining nodes need MAD, dot products and reciprocal-square-
root behavior. Do not substitute multiply-plus-add for MAD without establishing
the required floating-point semantics, or approximate away normalization.

The useful outcome is an actual original-content dependency map. The result
does **not** show that most game work can be removed. Component counts cannot
be divided into a performance saving: instruction costs, invocation frequency,
existing compiler hoisting, dependencies, memory traffic and occupancy differ.

Controls cover nine owned cases, 17 rejected inputs and 45 partial-write/swizzle
combinations. They qualify this limited dependency analysis, not shader execution.
Evidence:

- `Reports/local/jsnow-research-20261201/shader-dependencies-controls-v1/receipt.json`
- `Reports/local/jsnow-research-20261201/original-shader-dependencies-v1/receipt.json`

Reproduction (fresh output directories):

```sh
python3 Scripts/check_jsnow_shader_reuse_audit.py \
  --output Reports/local/jsnow-research-20261201/shader-controls-NEXT
python3 Scripts/audit_jsnow_original_shader_reuse.py \
  --inputs Reports/local/jsnow-bakery-20261110/material-draw-inputs-v2 \
  --controls Reports/local/jsnow-research-20261201/shader-controls-NEXT/receipt.json \
  --output Reports/local/jsnow-research-20261201/original-dependencies-NEXT
```

## Ordered experiments and decisions

Keep solved analysis separate from unfinished mechanisms. Each experiment has
an owned correctness control, an original-content integration step and a
measured adoption decision. An unsuccessful candidate is revised or replaced;
it never becomes a claimed target pass or a permanent reduced-quality goal.

### E1 — Automatic shader reuse contracts

- [x] Bind existing original shader inputs; derive conservative dependencies
  for a closed profile and retain explicit unsupported cases.
- [ ] Bind a candidate's original instructions, all input values, floating-point
  environment, shader/pipeline version and output/effect behavior. Include
  resource lifetimes, texture content, sampler state and derivative neighborhoods
  where applicable. Callback declarations alone are not purity proofs.
- [ ] Extract one actual, live expression into an offline prepared kernel only
  after its full expression and runtime values are known. Compare original,
  ordinary optimized Metal and specialized/CEMS candidates under changed and
  unchanged dependencies. Retain exact arithmetic ordering and failure behavior.
- [ ] Admit only if tracking, key construction, dispatch, misses and output
  traffic cost less than the eliminated work. If Metal already folds it, move
  to a more consequential region; do not count compiler work twice.

### E2 — Layered visibility and selective shading

- [ ] First define an owned reference case with a background, moving occluder,
  fresh camera changes, changing light, material edits and a deforming object.
  Keep hidden geometry available; a previous color image is insufficient.
- [ ] Preserve fresh visibility/depth. Cache shading in supported object/layer
  coordinates; invalidate with exact geometry, object lifetime, material, light,
  view and relevant caster dependencies. Invalidate old and new influence regions
  when objects move. Unknown dependence forces the original calculation.
- [ ] Compare each output with fresh reference rendering, especially newly
  visible surfaces, shadows/reflections, thin geometry and transparency. Begin
  with an exact closed subset; approximate reconstruction needs separate declared
  quality acceptance. Match capture timestamps and simulation state.
- [ ] Integrate with original GTA draw/shader/resource state when available.
  Include cache fill, allocation, eviction, visibility, composition and refresh
  spikes in cost. Run all-changing content and camera cuts; bound memory.

This is a new renderer investigation, not an implemented Amulet port. The current
GTA graph supplies no live original scene to qualify this integration yet.

### E3 — Simulation reuse and original compatibility

- [ ] Continue the actual reached Bink dependency and initialization work,
  preserving original bytes, memory permissions and explicit unsupported stops.
  Implement the real export/services; do not skip it with a successful stub.
- [ ] Identify a pure original simulation region from actual execution. Derive
  complete reads/writes, code/FP inputs, allocation lifetimes and allowed effects.
  Current stale-code dirty flags and raw writable pointers are insufficient.
- [ ] Cover every guest/backend write or disable reuse around unknown mutations;
  handle aliasing, address reuse, generation wrap, concurrency, exceptions and
  invalidation on actual time/RNG/event inputs. Compare full world state and
  effects with the uncached path under new player choices.

Simulation remains responsive and faithful. Invisible NPCs, mission timers and
physics may affect later visible events, so lack of visibility does not by
itself authorize suspending their game logic.

### E4 — Signed execution and automatic upload preparation

- [ ] For the first title, establish the signed-app route with its prepared
  code included. Separately investigate a permitted precompiled general runtime
  consuming validated programs/data for later uploaded titles. Measure its
  dispatch cost; do not assume native performance or App Store approval.
- [ ] Prepare incrementally as complete verified inputs arrive; key build
  products by original bytes, dependencies, compiler/runtime and recipe. Select
  the startup critical path and reuse unchanged preparation products.
- [ ] Publish immutable prepared manifests only after complete required products
  and the PDF's original first-scene check pass. The upload finishing is an
  event to evaluate readiness, not evidence that any title is playable.

### E5 — Telegram working set and real saves

- [ ] Connect the existing verified range-reader to the actual native guest
  file provider, including correct read/seek/handle/EOF/error behavior.
- [ ] Use locality groups, paged manifests, coalesced reads and bounded caches;
  evaluate cold starts, fast travel, cancellation, corruption, network loss and
  memory pressure. Permanent content stays in Telegram; live memory/necessary
  local data count honestly. Never promise zero working memory.
- [ ] Recover actual GTA save paths; journal/version changes, acknowledge
  payloads before committing a cloud root, retain conflicts, then restore after
  an interrupted session and fresh install. Preserve account ownership.

### E6 — Whole-stack phone budget and final product proof

- [ ] Obtain a representative original GTA scene plus novel player actions;
  complete graphics/audio/input and package delivery before a GTA phone claim.
- [ ] Record baseline and each candidate with the same scene, settings, output,
  runtime, ambient/brightness/charging and network conditions. Separate simulation,
  native rendering, generated views, repeated images and presentation cadence.
- [ ] Measure whole-app CPU with an explicit denominator, GPU activity/time,
  memory, transfers, battery/available power data and sustained thermal behavior.
  Utilization is not chip energy; CPU and GPU percentages cannot be averaged.
- [ ] Run the combined candidate, not a product of isolated speedup estimates.
  Require input latency, quality and tail frame pacing as well as mean cadence.
- [ ] Complete five uninterrupted hours of varied actual phone gameplay and
  fresh-install save restore. Keep all final targets open until direct evidence
  supports them; qualify later titles/versions independently.

## Budget equation and next adoption decision

For a representative interval, split baseline work into reusable shading `S`
and everything else `R`. Let `h` be the fraction of `S` actually avoided, and
`O` the complete added overhead. Candidate work is:

```text
candidate = R + (1 - h) * S + O
```

These must be measured on compatible units, separately for CPU/GPU/time/energy.
This is not a conversion between utilization and watts. Even a perfect cache
does not remove `R`. Cold fill and worst-case misses must be retained. A shader
that represents a small share of the interval cannot deliver a huge whole-stack
gain alone. Use this equation to decide which experiment can matter, not to
forecast a phone result from unrelated hardware.

Next concrete integration requires an actual expression's runtime values and
cost, plus a valid scene workload for E2. Until those exist, retain the static
map and advance the reached original dependency. Repeating the same bounded
startup or adding unused arithmetic opcodes cannot answer the performance
question. No GTA frame, iPhone GTA, 120-FPS qualification, 10% target or five-hour
heat result is established by this research/analysis experiment.
