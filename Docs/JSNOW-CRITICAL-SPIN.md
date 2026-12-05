# GTA's reached lock-initialization requirement

8 November 2026. GTA's original prepared startup now reaches
InitializeCriticalSectionAndSpinCount at 0x141809ff1, lock address 0x142f76610,
requested spin count 4,000. A lock is a shared-room key: one guest thread owns
it until that thread releases it. The same owner can take it recursively;
another thread cannot be told it owns the key while the first still holds it.
This is an actual body-call requirement, following the package lookup.

## Implemented scope

The [Windows API contract](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-initializecriticalsectionandspincount)
specifies that a single-processor system ignores the spin count. JSNOW exposes
one serialized virtual processor, so effective spinning is zero. Its trusted
owner must select the modern no-debug critical-section profile before the first
API call. Unknown configuration stays unsupported. This virtual model does not
create processing power or change the physical iPhone budget.

The initializer creates a real tracked lock and publishes its 40-byte x64
representation only after validating the complete writable guest object.
The modern no-debug representation matches the pinned Wine Windows-8-or-later
profile; no debug-object/list lifetime is fabricated. The object stays opaque
to callers. The configured profile has 64 bounded slots, sufficient to qualify
the 36-entry setup seen in GTA's code; legacy unconfigured mode retains 32.
Exhausting these runtime slots produces an explicit runtime memory stop, not a
fake successful initialization or an invented Windows failure response.

Enter/Leave track the actual guest owner and recursive count. A different
owner's Enter/Leave stops without granting ownership or mutating the object.
This fixes an existing false-ownership path. Contended scheduling is not yet
implemented. Live-object reinitialization and deletion while held remain stops;
unlocked deletion releases the tracked slot. Memory permissions, exact object
access and stale-code guards remain. No original executable or assets changed.

## Independent qualification

`Reports/local/jsnow-m6-20261108/spin-sdk-v4/receipt.json` records:

- O1 and O3 ASan/UBSan/warnings-as-errors: 20 real Windows-SDK imported/resolved
  cases per build, including 36/64 locks, explicit 65th-slot exhaustion,
  unknown profile, null/overflow/read-only/cross-page objects and full-width
  spin arguments. Exact state, untouched bytes and LastError are checked.
- Three real restricted-worker cases per build: wrong-owner Enter, wrong-owner
  Leave and unlocked acquisition/release. The test's restricted worker backend
  does not expand production CreateThread or TLS/FLS worker admission.
- All seven previous critical-section fixture regressions retain their results.
  All 65 prior exports stay stable; the new API is ordinal 66/RVA 0x1410.
- Existing observer behavior and its actual two-record serializer output pass.
  A real ARM64 iOS static archive compiles; it is not a signed phone game.

Earlier spin-sdk-v1/v2/v3 failures remain preserved: missing SDK offsetof
include, a test-private name collision, then a runner parsing two valid JSON
records as one. The corrected v4 runner validates both records explicitly.

## Original replay result

`gta-spin-startup-v1/receipt.json` now records 14 real initializer body calls,
each returning TRUE with zero LastError and the actual 40-byte unlocked state.
Addresses run from 0x142f76610 through 0x142f76818 in 40-byte steps. The code
examines 36 table entries; 14 calls were actually required. Do not describe
the owned 36-lock fixture as 36 observed GTA calls.

The original helper returns TRUE to its caller, which next calls 0x141816960.
The old translation expects first byte 0x34, but the live captured byte is 0x48.
The stale-code guard correctly stops with CODE_CHANGED before that function
runs. The 32 captured bytes describe a native Windows-service forwarding thunk,
not a new game world. No guard was bypassed or original byte patched.

Counts: 14,500,575,910 native-budget units, zero interpreted units, 76 API calls
and 16,416 units after the original rewrite boundary. The 778.062371671-second
diagnostic cost is not FPS. All frozen inputs matched; the full prior checkpoints
and pre-final recorded samples match. `spin-transition-v1.json` checks the
62-record API prefix, captured-clock/cookie arithmetic, all 14 before/after
objects, returned TRUE, actual caller return token and changed-code capture.
This is trace consistency, not an independent Windows execution oracle.

The replay restarts at the original entry and retains all limits. Unchanged
sealed core-only proof executables are reused after checking dependencies;
the changed startup host is freshly compiled. No phone was used.

`gta-captured-thunk-version-v2` now prepares the exact 32-byte capture as an
additional decoding view. All 42 prior window records and all operations outside
that capture remain identical. Original loaded image/executable assets match;
each new instruction still checks live bytes. The new partial edge remains an
explicit stop. Earlier preflight/schema mistakes are preserved. The separate
`gta-captured-thunk-startup-v1` replay completed: the original thunk executes
three further native instructions and reaches the actual FlsAlloc body with
callback address 0x141808674. That call stops explicitly because non-null
callbacks were unsupported. Counts are 14,500,575,913 native-budget units and
77 API calls; this is compatibility progress, not a frame-rate measurement.
See [the bounded FLS registration work](JSNOW-FLS-REGISTRATION.md).

Complete initialization, original graphics, interactive GTA, iPhone execution,
120 FPS/max settings, at most 10% CPU/GPU and five-hour heat remain unqualified.
