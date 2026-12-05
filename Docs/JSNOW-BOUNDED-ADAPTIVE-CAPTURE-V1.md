# Bounded callback acquisition draft — 27 November 2026

Source-only proposal. Nothing here implements acquisition, changes a runtime,
qualifies a callee or resumes a guest. The current array-compactor batch remains
one page. This is a Mac preparation diagnostic dependency of the PDF page 9
first-original-scene check, not a game frame or phone result.

The saved scalar-initializer observation ended at `0x140a5cccc`. Its count is
paired current guest data: `[0x14267dff8] = 00000000`; RCX/RDX/R8 all equal
`0x14267df00`. The 17 instructions / 59 bytes have existing scalar emitters.
Their effects have not run. The conditional qword-copy loop must retain its
original forward order and checked accesses; the final count RMW still needs
write permission when subtracting zero.

The evidence below is bound to:

| File under `Reports/local/jsnow-gta-intake-20261109/` | SHA-256 |
| --- | --- |
| `gta-scalar-initializer-startup-v1/receipt.json` | `dd5ec29c77cebbb0b43fb116aedd8ee7a8a3fef997eb336fbe84aabd4db7bd73` |
| `gta-scalar-initializer-startup-v1/reentry.stdout` | `4fdcd54b89aca0cfd3bc7c6ee5a18cdf2e1380afbeb078817d4de396bcb1891a` |
| `gta-observed-scalar-initializer-code-v1/prepared/manifest.json` | `3064065dec4ecbddd4eea00616c991a4bde50ce510512f5456c9e0feaa82eb92` |

## Corroborated loop, not a future execution trace

The final captured stack and the immediate parent's guarded direct CALLs agree:
`[0x7000fe98] = 0x140a512e9` follows CALL `0x140a512e4` → compactor;
`[0x7000fec8] = 0x140a513b0` follows CALL `0x140a513ab`;
`[0x7000fef8] = 0x140a51173` follows CALL `0x140a5116e`;
`[0x7000ff38] = 0x14196b304` follows CALL `0x14196b2ff`.
The constructor at `0x14196b2f4` reserves 0x28 stack bytes; its caller return at
`[0x7000ff68] = 0x141804ff4` matches the guarded indirect CALL at `0x141804ff2`.
These are corroborated saved return candidates, not new paired caller bytes.

The guarded callback loop is explicit:

| PC | Existing bytes and effect |
| --- | --- |
| `0x141804fda` | `488d1df7be1a00`: RBX = `0x1419b0ed8`, table start |
| `0x141804fe1` | `488d3de0ba1b00`: RDI = `0x1419c0ac8`, exclusive end |
| `0x141804fea` | `488b03`: RAX = qword `[RBX]` |
| `0x141804fed` / `0x141804ff0` | `4885c0` / `7402`: skip null callback |
| `0x141804ff2` | `ffd0`: CALL RAX |
| `0x141804ff4` | `4883c308`: RBX += 8 |
| `0x141804ff8` / `0x141804ffb` | `483bdf` / `72ed`: repeat while RBX < RDI |

The ancestor prologue `0x140a5113c` saves RBX at entry RSP+8 and RDI at +0x20
before reserving 0x38 bytes. Its corroborated entry RSP is `0x7000ff38`.
The captured saved slots therefore give cursor candidate
`[0x7000ff40] = 0x1419b8380` and end `[0x7000ff58] = 0x1419c0ac8`.
The cursor is slot 3733 of 8062. It is not the paused CPU's RBX, which the
compactor caller has repurposed. No paired bytes cover this table slot or its
successor in the completed observation. No future callback value is known.

## Smallest separate observer change

Keep the qualified host/pump/read protocol unchanged. A new versioned observer
must retain its single owned stdin pipe until all diagnostic phases complete;
the current observer writes one request batch and immediately closes it at
`Scripts/observe_jsnow_array_compactor_candidate.py:418`.

1. Bind the new actual result, original input, candidate manifest/roots, frozen
   runtime and saved frame evidence. Preserve the existing operand requests.
   Only if a newly corroborated cursor still selects this page, request paired
   `READ 0x1419b8000 4096` as image data through the existing checked reader.
2. Require the matching response sequence/address/length, admission, two fully
   readable identical copies and a still-open protocol. Check the anchor slot
   against the independently corroborated callback-entry candidate; otherwise
   omit expansion. Never substitute original-file table values.
3. Inspect at most 64 aligned slots from that cursor, bounded by the observed
   table end and this page: `[0x1419b8380, 0x1419b8580)` for this saved example.
   Null values are skipped. A non-null value is an acquisition candidate only
   if it is an exact entry in the unchanged receipt-bound root list and lies in
   the original executable image. Reject interior/non-root/out-of-image values.
   Table ordinal ranks candidates; it does not establish that they will run.
4. Deduplicate candidate pages against already paired current pages, requests
   and existing prepared windows. Preserve stale-code guards for old supported
   bodies. Acquire only a bounded missing-page prefix, then close stdin and
   validate the unchanged CPU/result/snapshot closure. Failed/denied/mismatched
   responses cannot supply bytes or trigger recursive requests.

One cumulative request ledger must cover all phases: at most 32 requests,
4096 bytes per range, 262144 bytes charged across both copies, including denied
requests, and the same pump's 30-second monotonic deadline. Keep the observer's
original process deadline; parsing, waits and the data decoder get no fresh
allowance. The fixed initial code band is unchanged and has its existing
separate bound. No read changes title permissions or grants execution.

Acquisition is not admission. The subsequent bounded planner must reserve its
actual reached frontier first and enforce the unchanged 512-window / 2-MiB /
131072-operation / 8192-root caps on the final merged graph, all seven extension
scopes and ten deliberate stops. The current parent has 506 windows,
1675061 captured bytes, 127216 operations and 8093 roots; the compactor page
uses one window. Extra pages are optional and must fit the actual remaining
headroom. A fresh paired read alone cannot refresh previously supported bytes.

Required owned checks before a new observer is consumed: split/coalesced output
lines, exact sequence binding, wrong anchor, denied/mismatched pair, stale root
or manifest, interior/non-root targets, nulls/duplicates/page edges, 64-slot cap,
cumulative request/byte limits across phases, EOF/deadline/cancellation and
unchanged CPU/result/snapshot closure. There is no guest step after publication,
checkpoint, fabricated API response, new root, or caller/callee substitution.
