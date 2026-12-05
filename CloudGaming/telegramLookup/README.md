# Arithmetic through Telegram file reads

This experiment tests the owner's proposed mechanism: encode calculations as
files/messages and use Telegram operations to obtain answers. It uses one
temporary document in the existing owner's Saved Messages, with no bot, paid
host, Serverless, Cocoon, phone operation or game payload access.

The mechanism works for a finite, precomputed arithmetic table. It does not
execute an uploaded CPU/GPU program on Telegram. Offline table generation runs
on the development Mac; client code addresses pages, selects carry inputs and
assembles results. Telegram serves stored byte ranges. Preserve this attribution.

## Mechanism

Store every result of `a + b + carry` for byte inputs `a,b` and one carry bit.
Each result contains a byte plus a carry byte: 131,072 entries, 262,144 bytes.
The absolute byte address is `(a << 10) | (b << 2) | (carry << 1)`.
Requests use aligned 4,096-byte pages accepted by the ordinary file API.

Four byte operations form a32-bit sum with final carry. The sequential baseline
fetches four pages. The optimized mode fetches all unique required pages together
(one to four), then propagates carries locally. A page contains both possible
carry inputs, so this avoids an incorrect assumption of four mandatory serial
round trips for addition. A second kernel feeds each full result into the next
operation, testing four genuine state-dependent request barriers.

No runtime callback reads the locally generated table: it reads an actual
Telegram page. Oracle calculations run locally outside the measured operation.
This distinction does not mean the overall experiment has zero client compute.

## Actual result

See `Reports/local/hallow-telegram-lookup-20261029/RESULTS.md` from the repository
root, and its `live-v1` raw receipts.

- Exhaustive independent bit-adder verification:131,072 cases;268 local32-bit
  cases across both modes;10 invalid-input/response cases rejected; corrupted
  output is detected by the oracle.
- Live:20 correct32-bit sums,67 arithmetic file RPCs,274,432 arithmetic response
  bytes. Median sequential operation1,412.06ms; prefetched382.67ms. Four dependent
  optimized operations total1,474.94ms. These are operation times, not game FPS.
- One test document uploaded, independently read back and removed;0remaining.
  Existing authorization/config/inventory bytes unchanged;0game payload bytes
  read and0game messages modified. Main HALLOW was not operated on.
- Independent recomputation:130 checks pass. No game execution, GPU throughput,
  phone CPU/GPU budget, thermal behavior or120-FPS game result was measured.

This short Mac/network run is not an endurance or server-only timing study.
Warmup/readback are recorded separately. Modes alternate order across the same
eight operand pairs. Prefetch has at most four concurrent reads; there is no
account multiplication, flood-wait bypass or unbounded request loop.

## Reproduce

From the repository root, using the existing server virtual environment:

```sh
CloudGaming/server/.venv/bin/python Scripts/test_hallow_telegram_lookup.py \
  --output Reports/local/lookup-reproduction
```

Default mode is offline. Live mode additionally requires `--live-telegram`, an
already-authorized `--session`, private `--api-config`, and the bound owner's
`--original-inventory`. It creates one test message in that account's Saved
Messages. It never asks for a code/password, writes a session file or contacts
another person/bot. Output must be a new directory. Cleanup requires exact
ownership/caption/filename/document identity and full-byte readback; it refuses
to delete an unverified or changed message. A private binding is retained for
diagnosis. Treat an incomplete cleanup as incomplete, not a passing run.

Sources:
[Telegram file transfers and alignment](https://core.telegram.org/api/files),
[partial-file method](https://core.telegram.org/method/upload.getFile).

## What a different design would still need

Small lookup tables reduce storage by requiring more runtime selection and
composition. Moving all tables into client memory avoids network round trips
but moves their evaluation to the client. A naive uncompressed table with two
arbitrary32-bit inputs and a4-byte output has2^64 entries:64EiB. This is a
calculation for that representation, not a lower bound on every algorithm;
addition itself has a very compact algorithm. Compression needs an evaluator.

No documented file/message operation tested here evaluates arbitrary game
instructions, follows a game dependency graph autonomously, runs Windows/PC
APIs, or renders/encodes a newly computed game frame. This experiment supplies
neither a general PC runtime nor an authorized Telegram-side executor. Those
remain necessary for the current Telegram-only product requirement.
