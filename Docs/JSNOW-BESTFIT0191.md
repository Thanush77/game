# Actual GTA startup: one reached Windows text conversion

10 November 2026 (IST). This is the invention PDF's native-code/Windows-shim
preparation stage. It contributes to original game initialization; it does not
establish a game scene, complete bake, phone execution or performance.

In simple terms, GTA builds a table of capital letters. One letter, **Ƒ**, has
no exact Windows1252 representation, so Windows uses its documented closest
match, byte `83`. JSNOW previously stopped at that letter. The change adds that
specific documented conversion and preserves all existing rejection checks.

## Investigation before implementation

The earlier `gta-reverse1252-startup-v1` retained 141 backend records but did
not capture the complete input of its last rejected WideCharToMultiByte call.
A possible best-fit requirement was only a hypothesis. The new
`gta-reverse-input-v1` observes the same unchanged original entry, prepared
code/runtime, limits and final boundary. It records 14,500,583,201 native-budget
units, 144 dispatches and 141 backend records, with no interpreted instructions.

After the terminal slice, the observer uses checked read-only guest accesses
to capture all 512 input bytes and the two optional pointer arguments. A full
CPU-object comparison and source-byte comparison reject any observation mutation.
Both optional pointers are actually NULL. Source SHA-256:
`753f2a8d523a64692a8114830e3d976d208fa8ff355b91bf1b992130d2b43719`.
Of 256 input words, 255 have exact direct representations. Index 131 is U+0191.
The actual call at `0x141812b38` requests code page 1252, flags zero, source
`0x7000f420`, 256 words, destination `0x7000fb60`, capacity 256 bytes.

The primary [Microsoft Windows1252 best-fit data](https://www.unicode.org/Public/MAPPINGS/VENDORS/MICSFT/WindowsBestFit/bestfit1252.txt),
SHA-256 `72ea23c939c5b26fae7aded0207b327e2f3902d7d3c168d7087f5cfc38ee76a9`,
defines U+0191 → byte 0x83. This is a best-fit conversion because the same byte
decodes directly to U+0192, the lowercase letter. The
[Windows API contract](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-widechartomultibyte)
distinguishes best-fit mapping, flags and default-character options; implementing
this observed subset does not qualify arbitrary replacement/default modes.

## Smallest implementation and verification

`jsnow/Windows/PreparedWin32.c` adds U+0191 → 0x83 after its unchanged direct
mapping search. Only zero flags and NULL default/used-default pointers remain
admitted. Other non-direct words still stop explicitly. The complete checked
snapshot, query/output behavior, 4,096-unit limit, short-buffer/overlap stops,
thread errors, page permissions, session isolation and untouched output on
unsupported input remain. No game byte or guest control flow is patched.

`bestfit0191-v1/receipt.json` qualifies the actual 256-word captured input:

- O1 and O3 with ASan/UBSan: 26 source-built/imported/resolved SDK cases,
  seven configuration cases and 56 direct/rejected cases at each level.
- All 256 earlier direct mappings retained; the new captured uppercase table
  produces the exact 256 expected bytes. Query, terminated input, embedded NULs,
  unaligned source/output, read-only input and high DWORD ABI bits are covered.
- Other best-fit characters, surrogate words, nonzero flags, optional pointer
  modes, insufficient output, read-only output and cross-allocation writes stop
  without partial publication. Five retained core guards pass.
- The actual fixture/native Win32 pieces compile as a partial ARM64 iOS static
  archive. This is not a signed complete game or iPhone installation.

The old rejected converter source is sealed in `bestfit0191-before-v1`.
Primary-reference checks and source captures are separate from a Windows game
oracle: no independent full Windows GTA run or complete state equivalence is
claimed. Earlier raw receipts remain unchanged.

## Original-game continuation

**Completed original run:** `gta-bestfit0191-startup-v1` takes 604.512 seconds,
14,500,590,097 native-budget units / 145 dispatches / 142 backend records.
The exact earlier call 141 returns 256 with error 0; the next observed
EnterCriticalSection call also succeeds. GTA then reaches the original
`F0 0F C1 01` at `0x1418104c7`: LOCK XADD dword [RCX], EAX.
`bestfit0191-transition-v1.json` verifies the 140 earlier records / 34 states,
the supported request's identity, a 6,896-unit / one-dispatch advance and five
altered-evidence rejection controls. This passes the actual conversion boundary;
it does not complete game initialization. The next instruction work is recorded
in [the locked-add report](JSNOW-LOCKED-XADD.md). The pre-run paragraph below is history.

`gta-bestfit0191-startup-v1` was the sole build/run. The harness, original
entry/image, prepared code windows, explicit en-US test profile and original
safety limits are retained. It does not restore a guest checkpoint or skip
instructions. The comparison requires all 140 earlier handled records and the
newly supported call's exact identity/result; it cannot count a longer loop or
larger budget as a successful initialization. Freeze its sources until done.

Evidence root: `Reports/local/jsnow-gta-intake-20261109/`.

```sh
python3 Scripts/check_jsnow_bestfit0191.py \
  --output Reports/local/jsnow-gta-intake-20261109/bestfit0191-NEXT
python3 Scripts/run_jsnow_bestfit0191_startup.py \
  --checks Reports/local/jsnow-gta-intake-20261109/bestfit0191-NEXT/receipt.json \
  --output Reports/local/jsnow-gta-intake-20261109/gta-bestfit0191-startup-NEXT
```

Actual first-scene assets/shaders/material binding, complete initialization,
legitimate signed delivery, interactive iPhone gameplay, 120FPS/max-quality,
~10% power and five-hour thermal qualification are unfinished. Original asset
preparation now has a separate [verified resource path](JSNOW-GTA-ASSET-DECODE.md).
