# GTA startup: the reached two-byte return

10 November 2026. The character-classification replay completed in 618.628
seconds, at 14,500,579,433 native-budget units and 128 API dispatches. The
actual GetStringTypeW call returned 1, with LastError still 0. Original code
then passed its stack-cookie comparisons and reached `0x14180b864`, whose
actual first two bytes are `F3 C3`. This is startup execution, not a GTA frame.

In simple terms: GTA finished this piece of text setup and asked to return to
its caller. JSNOW recognized the one-byte return but stopped on this two-byte
form. The fix teaches JSNOW that exact form; it does not skip the game function.

## Evidence and implementation

Evidence is under `Reports/local/jsnow-gta-intake-20261109/`:

- `gta-character-type-startup-v1/receipt.json` retains the original-entry run.
- `character-type-transition-v1.json` compares 124 earlier backend records and
  34 representative states. Five altered-evidence controls reject. Its cookie
  calculation and final RCX rotation agree with the actual successful original
  cookie-checker path. The complete 512-byte classification output was not
  separately sampled.
- `repeat-return-before-v1/manifest.json` seals the previous compiler source.

`PreparePE.py` admits exactly `F3 C3`, length two, a near-return opcode with
the expected repeat field and no other prefix state. It uses the existing
checked return operation: read the eight-byte stack token, validate its return
site, then update the guest instruction pointer and stack pointer. Execute
permissions, current instruction bytes, stack bounds and return-site checks
remain active. No runtime C, original executable or game asset is changed.

Qualification compares ordinary and prefixed returns on this Mac's Intel CPU,
runs an original source-built Windows PE fixture through JSNOW, checks all CPU
fields and unchanged stack bytes, and rejects inaccessible stacks, unapproved
return targets, non-executable code and changed instruction bytes. Other prefix
forms are not newly admitted by this narrow classifier.

The retained v1-v3 attempts exposed two mistakes in the new test: a return does
not change the arithmetic emitter's `completed` scratch field, and the existing
core reports an unapproved return token as ABI error 4. Correcting these test
expectations did not change runtime behavior or relax a guard.

`repeat-return-v4` passes at both sanitized O1 and O3: one complete PE fixture,
64 full CPU cases and seven rejected cases at each level. All 128 Intel cases,
five prior core guards and a partial ARM64 static archive compilation pass.
This archive is compilation evidence, not a signed iPhone game.

The actual `gta-repeat-return-startup-v1` replay completed in 611.931 seconds,
with 14,500,581,189 native-budget units / 133 API dispatches. The return passed:
the run advances 1,756 units and five dispatches to an actual code-version
boundary at `0x14181b830`. The earlier 125 backend records and 34 representative
states compare successfully. No code checkpoint was restored or instruction
skipped, and all safety limits stayed unchanged.

Its raw receipt remains **INCOMPLETE**: the observer filled its 128-record
buffer and the launcher's complete-trace assertion rejected the report. Three
new records are captured; later backend invocations are unrecorded. Their
number, names, arguments and results must not be invented from the API counter.
`repeat-return-transition-v1.json` verifies only the captured prefix, actual
stop, source/input/guard bindings and five altered-evidence controls. Its
`apiTraceComplete` flag is false; this is not a repaired full trace.

The next [case-map investigation](JSNOW-CASE-MAP.md) uses a separately qualified
1,024-call observer and a byte-guarded candidate for the actual next window.
Both original observer files and the failed raw receipt remain unchanged.

GTA initialization, graphics, interactive gameplay, a full prepared package and
iPhone qualification remain separate milestones. The PDF's first-scene Mac
smoke test must pass before private prepared-package upload. USB is not needed
for this compatibility step.
