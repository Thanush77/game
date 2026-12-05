# jsnow connected native regions

HALLOW's first-party compiler now joins connected x64 instruction blocks into
one native routine compiled before application signing. The runtime imports
register state once, follows supported original branches and publishes the
completed prefix once. This extends the existing checked CPU; it adds no
provider, account, helper application or downloaded executable code.

The current candidate supports bounded integer operations and checked reads
through two borrowed 4 KiB views. It rejects guest stores, unsupported
instructions, calls and stack/base-pointer changes. Every actual read remains
bounds checked, including addresses changed by preceding instructions. Missing
views defer the exact prefix to the retained CPU. Code bytes/permissions are
checked on entry; code hooks, stop addresses, mapping changes, budgets and
deadlines retain ordinary behavior. Existing copy/search specializations keep
priority. No game files or accounts were modified.

`CompileRegions.py` independently decodes bytes through the existing decoder.
It discovers connected regions with two to eight pieces. Captured register or
memory contents are excluded from native code and its registry. Selection
currently uses a saved block manifest, so it is not universal automatic
conversion of every uploaded game. The implementation still uses a physical
processor wherever it executes; storing its package in Telegram does not
execute it there.

The runtime has both a build gate (`PC_JSNOW_SIGNED_REGIONS` with
`PC_BLINK_AOT_BLOCKS`) and an explicit opt-in
`uc_blink_enable_signed_regions()`, after block/AOT enablement and before
mapping. It defaults off. The protected installed HALLOW was not changed.

29 October final candidate: two entries, `0x1412fee60` and `0x1412fee92`,
sharing two captured code pieces. Local release timings, six alternating
trials of 2,000 calls per mode, include state reset and public CPU run overhead:

| Entry | Existing block dispatch, median ns/call | Connected region, median ns/call | Local ratio |
|---|---:|---:|---:|
| `0x1412fee60` | 6,290.75 | 3,788.25 | 1.6606× |
| `0x1412fee92` | 6,054.50 | 3,538.75 | 1.7109× |

These are local CPU-call measurements with authored input state. The code
pieces match retained runtime profiles from the earlier GTA-startup session.
Their bytes do **not** match the static uploaded executable at the corresponding
PE offsets; the cause was not established. `capture-provenance.json` records
both facts. Eligibility still requires an exact match to live runtime bytes.
No whole-game speedup, current GTA compatibility, Telegram execution, phone
CPU/GPU percentage, game FPS or endurance measurement follows from this table.

ASan/UBSan differential checks compare registers, flags, control flow and exact
retirement against the retained reference. They exercise code mutation, writable/
NX code, hooks, interior stops, missing/read-only views, allocation replacement
at the same address and dynamic addresses leaving their borrowed views.
The iOS adapter, generated routines and unchanged default adapter compile.
The default adapter has no region-registry dependency. The generated iOS code
has no executable-memory/debugger imports. A candidate CPU archive is built;
it has not been linked into an app or installed.

Evidence is at `Reports/local/jsnow-20261029/connected-regions-v4/`:

- `generated/manifest.json`: compiler/source seals and admitted pieces.
- `capture-provenance.json`: retained capture and static executable comparison.
- `verification/result.json`, `checks.json`, `timings.json`: raw results.
- `verification/libjsnow-cpu-regions.a`: optional arm64 iOS18 CPU component.
- `RESULTS.md`: measured scope and earlier candidates retained as history.

To regenerate, use a fresh output directory for each command from the repository
root; the original retained decoder is used below:

```sh
python3 jsnow/Compiler/CompileRegions.py \
  --block-manifest Reports/local/jsnow-20261022/signed-compiler-v1/generated/manifest.json \
  --decoder Reports/local/jsnow-20261029/connected-regions-v1/decode-blocks \
  --checked-memory --entry 0x1412fee60 --entry 0x1412fee92 \
  --output Reports/local/jsnow-regions-fresh/generated
python3 Scripts/verify_jsnow_regions.py \
  --generated Reports/local/jsnow-regions-fresh/generated \
  --output Reports/local/jsnow-regions-fresh/verification
```

The initial register-only candidate was slower than existing dispatch and
remains disabled. The first memory candidate's timing harness failed to reset
changed registers between calls; its incomplete receipt is retained and its
failed timings are not used. Subsequent recordings reset changed state equally
in both modes. The final candidate borrows views across the whole region and
keeps the existing specialized paths ahead of the new dispatcher.
