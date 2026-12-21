# JSNOW gameplay-source retriever implementation plan

10 December 2026. Implements the current prepared-world direction in
JSNOW-GTA-EXECUTION-PLAN-20261210.md and the user's request to review God's
Eye and recent Claude work before retrieving game-specific behavior data.
The existing surface-light, Telegram, input and save components remain useful.

**Goal:** retrieve accessible original XML/metadata definitions with exact
source provenance and report the missing inputs needed by a game-specific
rules provider. This is a data-preparation tool, not a GTA rules engine.

**Architecture:** reuse the bounded RPF archive reader for directory inventory
and unencrypted binary payloads, without passing decryption material. Parse
readable XML into ordered element/attribute/text records and plain PSO into
typed, hash-identified fields without guessing physics units or changing values.
Keep encrypted entries and script/engine requirements explicit. No game execution,
app replacement, keys, network access, archive writes or protection bypass is
part of this tool.

**Stack:** Python standard library and jsnow/Bakery/rpf_archive.py.

## Evidence reviewed

- HANDOFF-20261209.md and HALLOW-GAME-INTERFACE.md: God's Eye preparation,
  surface-light rendering, same-account Telegram storage and small rules layer.
- jsnow-neural-ledger/progress.md, 7–10 December: W3 importer not yet tested
  on an original Witcher file; today's Sponza surface-light run and GPU ramp
  provide test-scene evidence, not GTA performance. The thirty-minute heat
  attempt drew nothing because HALLOW was backgrounded while locked.
- Witcher-profile run 2: 119.8 FPS / 10.8% GPU mostly without scenery; final
  close-up with views present 42% GPU. No <=20% GTA result follows.
- Original cached common.rpf inventory: 529 XML/meta/YMT/YSC candidates, 528
  marked encrypted and one unencrypted binary XML. No encrypted payload was
  opened in this inspection. A repack label does not establish data availability.

## Checks and limits

- Maximum 8 MiB per XML document, 32,768 XML elements and depth 64.
- Read XML only as UTF-8/UTF-8 BOM; reject DTD/entity declarations, namespaces,
  processing instructions, malformed XML and control characters not allowed by XML.
- Bound archive candidate payload expansion to 32 MiB total. Retain per-entry
  failures explicitly. Existing archive read and decompression limits still apply.
- File identity: archive SHA-256 plus entry path and payload SHA-256.
- Fresh private output directory; preserve original input bytes. No automatic
  enablement of GTA Play, gameplay qualification or title-equivalence claim.

## Task 1 — source-preserving XML reader

Files: jsnow/Bakery/gameplay_sources.py; Tests/test_gameplay_sources.py.

- [x] Write success tests for ordered repeated elements and exact numeric strings.
- [x] Write rejection tests for DTD/entity content, excessive input/depth/nodes,
  unsupported namespace/encoding, malformed XML and invalid caller input.
- [x] Watch the missing implementation fail, implement parse_definition(data),
  and run the focused tests. Result: root tag, ordered nodes and source digest.

## Task 2 — bounded RPF candidate retriever

Files: jsnow/Bakery/gameplay_sources.py; Scripts/retrieve_jsnow_gameplay_sources.py;
Tests/test_gameplay_sources.py.

- [x] Test a source-built plain RPF fixture containing one valid metadata file,
  one encrypted entry and a script candidate. Encrypted/script entries must
  remain blocked, and payload reads must not include the encrypted bytes.
- [x] Implement retrieve_archive(read_at, size, source_sha256): candidate inventory, readable definitions,
  explicit encrypted/unsupported entries, source hashes and unqualified flags.
- [x] Test malformed entries and aggregate payload limits. Implement CLI with a
  fresh Reports/local output directory, private permissions and no overwrite.
- [x] Run the retriever against the already cached common.rpf; record actual
  counts and the next missing source categories without claiming gameplay.

## Task 3 — delivery boundary

- [x] Inspect the result and update the Codex coordination entry with actual
  outputs and limitations. Keep game-specific semantics, actor/vehicle data,
  original missions/saves, mobile integration and performance gates open.

This retriever can supply data to a future provider; it cannot infer complete
engine-native behavior from parameter tables. Protected inputs need an authorized
readable export or another legitimate data path. The two-hour budget does not
establish complete GTA implementation or the requested phone measurements.

## Implemented result

Eleven focused tests pass (first observed failing before their implementations).
They cover XML order and source values, mixed content, UTF-8 BOM, input/depth/
node bounds, DTD/entities/namespaces/encoding rejection, aggregate archive
limits, untouched encrypted payloads, explicit script stops, retained valid
entries after invalid XML, catalog hash mismatch, symlink rejection, private
output and overwrite refusal. Commands:

```sh
python3 -m unittest discover -s Tests -p test_gameplay_sources.py -v
python3 Scripts/retrieve_jsnow_gameplay_sources.py \
  --archive Reports/local/hallow-gta-interface-20261209/live-intake-v2/Source/common.rpf \
  --expected-sha256 211bc36d03c0039c67e63b81d523b55345678cc09d48e24f8545311b10d89453 \
  --output Reports/local/jsnow-gameplay-sources-20261210/common-NEXT
```

The actual source-matched v2 result inventories 529 candidates, marks 528
encrypted, and retrieves data/fragment.xml: 5,633 original uncompressed bytes,
145 elements, root rage__fragTuneStruct. It describes fragment/damage tuning,
not all GTA rules. The payload-read budget used 5,633 bytes; total archive
directory/payload reads were 51,464 bytes. The source was opened read-only.
No protected payload, app, account, gameplay or phone was modified/executed.
The creator confirmed that only repack archives, not readable rule exports,
are currently available. An arbitrary readable XML export is also supported:
use --definition PATH instead of --archive PATH.

Evidence: Reports/local/jsnow-gameplay-sources-20261210/common-v2/
definitions.json and receipt.json. The earlier v1 result is retained.
The broader test_jsnow_*.py check ran 68 tests and reported 15 errors, all
FileNotFoundError: deleted historical reentry.stdout inputs and a historical
decode-pe path. It is not a green suite. Exact affected tests and traces are
in broader-check.json and broader-check.log alongside the v2 output.

## Ranked research findings and work required

The following are implementation directions, not solved or guaranteed results.
The current shared-world engine's rules describe its own test characters and
carts. Its saved state and visuals do not establish GTA behavior.

| Boundary | Concrete solution direction | What must be established before calling it done |
|---|---|---|
| Protected/unavailable definitions | Use authorized readable exports from the owned input, then the new hash-bound importer; report missing records and versions | Actual vehicle, weapon, character and relevant mission definitions; no protected-access workaround is supplied |
| Engine behavior behind scripts/tables | Implement a game-specific provider behind the existing input/draw/event bridge, with deterministic updates and an explicit supported-operation set | Reference behavior for movement, collisions, vehicle handling, NPCs and each supported mission; a native-function name is not its implementation |
| Original characters and animation | Add readers for source skeletons/clips and adapt the actor/skin importer rather than copying test-world characters | Correct rig, clip timing, root motion and interactions on original assets |
| Missing world and material semantics | Resolve the unmatched original placements/LODs and required materials; extend God's Eye lighting for the supported materials | Existing partial area remains incomplete; its 10.30/255 two-view diagnostic still misses 6.0, and is not a PC visual comparison |
| Streaming/cache stalls | Reuse surface tiles, source hashes, dependency-aware prefetch and the bounded cache; require essential visible content before the timed interval | Actual cold-network traversal with missing-content counters; a sky-only frame cannot qualify performance |
| Real game saves | Version and persist the provider's actual entities, mission variables, inventory and vehicle state through existing Telegram save transport | Reload reproduces those states; existing test-world/camera saves are not original GTA saves |
| 120 FPS and <=20% workload | Profile actual drawn gameplay with Metal counters and energy observations, then optimize critical passes, materials, LODs and memory access | Frame timing, visual quality and workload qualified together; busy time alone is not peak GPU capacity or power |
| Five-hour heat | Use thermal-state and frame logs while the complete game remains foregrounded, including network and charging conditions | A real five-hour completed run; the logged backgrounded thirty-minute attempt cannot count |

The first playable original-title dependency is the source-supported behavior
provider. Reading tuning XML is useful input to it; it does not replace the
provider. Native EXE compatibility remains a separate possible route for exact
behavior, not the currently selected prepared-world route. There is no measured
basis to promise all of these in two hours or arbitrary AAA-game compatibility.

Primary references reviewed on 10 December:

- [Cfx data files](https://docs.fivem.net/docs/game-references/data-files/):
  identifies handling, vehicle, weapon, animation and population data files.
- [Cfx native functions](https://docs.fivem.net/docs/scripting-manual/introduction/about-native-functions/):
  scripts invoke functions provided by the game. Inference for JSNOW: importing
  tables or script calls does not implement those underlying functions.
- [Apple live GPU profiling](https://developer.apple.com/videos/play/tech-talks/10001/):
  GPU activity depends on clock speed; busy percentage alone does not establish
  peak-hardware usage. No new hardware counters or energy figures were collected here.
- [Apple Metal performance analysis](https://developer.apple.com/documentation/xcode/analyzing-the-performance-of-your-metal-app):
  trace CPU, GPU, display, resource and thermal behavior together.
- [Python Expat interface](https://docs.python.org/3/library/pyexpat.html):
  event handlers and explicit DTD/entity/encoding handling used in the reader.

## Follow-up: supplied GitHub links and actual binary definitions

The creator asks whether another GTA package is required and then excludes
missions: current acceptance is original GTA free roam in HALLOW. This does
not establish that the reported 47 GB archive contains no mission files; it
changes the requested runtime scope. Mission implementation is not a blocker
for this scope. Original movement, driving, collisions, NPC interactions,
relevant combat/wanted behavior, audio and persistent state still are.

The supplied short links resolve to:

- [gta5-save-converter](https://github.com/rkzofficial/gta5-save-converter):
  Enhanced PC-to-PS5 save conversion. It is not an asset reader, free-roam
  runtime or source of original engine behavior. No integration was made.
- [rage-cli](https://github.com/VIRUXE/rage-cli): preparation and inspection
  commands over archive, format and rendering libraries. Its useful parts
  here are asset/dependency and metadata readers. The project is Unlicense;
  copied dependencies would each need their own licence review.

Pinned references inspected, not executed or installed:

| Repository | Revision | Relevant finding |
|---|---|---|
| VIRUXE/rage-cli | 8bfd2ce9ec19924d0204d181ebd7b5553f98ed42 | Preparation CLI; neither a GTA runtime nor a game package. Its documented Enhanced conversion still omits several asset types. |
| VIRUXE/rage-formats | f31f11b137ac14884ff5ea5d8209755f6cd03e9b | PSO schema/value layouts are useful now; collision, navigation and skeleton readers are useful future references. Its YFT rendering reader explicitly excludes articulation/masses; the YBN triangle flattener skips primitive shapes. |
| VIRUXE/rage-render | 309917e515d9b2607025140a4c96dffb468aa654 | Offline CPU rasterization and static GLB export. The inspected exporter has no glTF skins or animation tracks; export alone cannot make a player move or a vehicle drive. |

Source hashes/licence and inspected files are retained privately in
Reports/local/jsnow-rage-review-20261210/source-v1/. No Rust toolchain or
third-party runtime was installed. Existing cached YDD165, YFT162 and YTD13
resources match the Legacy-format path. If more source content is eventually
needed, start with the edition/build and file inventory of an owned complete
GTA V Legacy installation, then request specific matching files. A different
repack or a clean installation alone does not supply a missing engine.
No new large download, purchase or replacement package is needed for the
definition retrieval implemented here.

### Actual improvement and result

Added pso_definition.py and integrated it into the existing retriever and CLI.
It reads the PSIN/PMAP/PSCH sections, validates blocks/schemas, and follows
supported scalar, string, hash, structure and array fields. Source values,
hash identities, float storage bits, enum records and Count1/Count2 are retained.
No field hash is labelled with a guessed meaning. Array-info descriptors and
pointer slots follow the recorded layout; unknown members stay UNSUPPORTED.
Depth, total values, schema records, structure bounds, block bounds and cycles
are checked. XML retains its previous limits and encrypted payloads stay skipped.

An initial assumption that Count2 was always capacity rejected a valid peds
string. The pinned PSO reader and CodeWalker's GetString show that character
pointers instead use min(Count1, Count2) when Count2 is nonzero. This was
corrected, both counts are preserved, and block bounds remain mandatory.
The source reference also led to an unsigned byte enum regression: 255 stays
255, while signed 32-bit enum -1 stays -1. Unsupported enum subtypes stay stops.

The fresh x64a-pso-v2 result verifies the original Telegram-bound archive SHA:
1738c8481fb46c31439ca112e937953de69bbd135c1a50baea04b1d1a5f3dd31.

| Candidate status | Count |
|---|---:|
| PSO root tree decoded with no unsupported fields | 50 |
| PSO root tree partly decoded, explicit unsupported fields retained | 14 |
| XML definition retrieved | 75 |
| Binary metadata reader still required | 395 |
| Explicit definition-complexity limit | 3 |
| Total candidates | 537 |

The 395 unsupported metadata cases comprise 356 RSC7 resources and 39 RBF
binary definitions. They are not falsely labelled malformed XML. The three
complexity-limited PSOs are carcols, carvariations and cameras. Existing limits
were retained. A complete root-tree decode means the supported schema fields
were read; it does not certify that game behavior or all unused bytes were
interpreted correctly.

Recovered PSO trees include peds, player abilities, firing patterns, movement
tasks, player info, vehicle AI/task tuning, wanted tuning and population groups.
These provide original parameters, not the engine operations consuming them.
An additional source-byte check verifies 126,615 directly stored field values
across recovered PSO trees. That is byte-provenance evidence, not an independent
gameplay/Windows behavior oracle. Original source/current code and result
digests match; result-v2.json retains the counts and qualifications.

All 24 focused cases pass: 11 PSO reader cases and 13 retriever/CLI cases.
They cover byte order and exact bits, inline/dynamic structures and arrays,
string counts, enums, partial/unsupported formats, malicious/cyclic pointers,
cross-structure reads, aliases, truncation, depth/value limits and original
source/output guarantees. The earlier historical-suite missing-file errors
remain unresolved; this does not claim that suite is green.

```sh
python3 -m unittest discover -s Tests -p test_pso_definition.py -v
python3 -m unittest discover -s Tests -p test_gameplay_sources.py -v
python3 Scripts/retrieve_jsnow_gameplay_sources.py \
  --archive Reports/local/hallow-gta-interface-20261209/live-intake-v2/Source/x64a.rpf \
  --expected-sha256 1738c8481fb46c31439ca112e937953de69bbd135c1a50baea04b1d1a5f3dd31 \
  --output Reports/local/jsnow-rage-review-20261210/x64a-pso-NEXT
```

No app/phone operation, game execution or gameplay qualification occurred.
No original archive was changed. The first v1 result is retained; v2 corrects
status classification of RBF and explicit complexity limits. Final evidence:
Reports/local/jsnow-rage-review-20261210/result-v2.json and x64a-pso-v2/.

### Research paths for the remaining free-roam work

Reddit was searched for leads; technical choices below are tied to actual
source/documentation rather than an unverified comment promising a port.
The nine-issue blueprint remains in JSNOW-GTA-EXECUTION-PLAN-20261210.md.

- **Asset/animation/collision inputs:** rage-formats plus
  [CodeWalker YCD](https://github.com/dexyfex/CodeWalker/blob/master/CodeWalker.Core/GameFiles/FileTypes/YcdFile.cs)
  and [Sollumz](https://github.com/Sollumz/Sollumz) provide concrete readers/export
  references. Preserve rig, root motion and collision primitive support; a
  static model export cannot close those gaps.
- **Original free-roam operations:** implement movement, collision resolution,
  vehicle integration and NPC/task transitions against explicit reference
  behavior, consuming these exact source parameters. The
  [Cfx native-function contract](https://docs.fivem.net/docs/scripting-manual/introduction/about-native-functions/)
  confirms that scripts call functions supplied by the game. Data access and
  function names do not supply their implementation. No complete independent
  original-behavior provider was established by this research.
- **Visual cost:** combine the existing surface-light path with material/LOD
  correctness and dynamic actors/effects. [Seurat](https://github.com/googlevr/seurat)
  is a concrete static-scene simplification reference with a constrained view
  region; it does not supply free-roam rules or all dynamic lighting. Any new
  hybrid approximation must meet the unchanged image test on actual scenes.
- **State/delivery:** persist the actual free-roam state and its package/schema
  version through HALLOW's existing Telegram transport. Gate Play on supported
  dependencies/provider; do not substitute camera saves or generic NPC rules.
- **Performance/heat:** qualify actual content, correctness, frame time, energy
  and five foreground hours together. No inspected project establishes our
  120-FPS/<=10-or-20-percent/maximum-quality/five-hour combination for GTA.

Next correct boundary: identify source field meanings and implement a bounded
free-roam operation against a real behavior reference. The current data alone
does not establish those semantics; do not invent a GTA operation or claim
100% compatibility based on successful metadata retrieval.

### Automatic preparation and update check, 10 December

Scripts/prepare_hallow_gta.py now combines source inspection, verified cache
reuse, XML/PSO decoding, bounded Telegram range retrieval and resumable pass
reports. The actual base/update run is under
Reports/local/hallow-auto-preparation-20261210/run-v2/. Section 9 of
Scripts/HALLOW-GAME-INTERFACE.md gives the single resume command and scope.

Its update.rpf directory is plain and contains 667 definition candidates:
589 encrypted binary payloads, 64 resource entries and 14 plain binaries.
The automatic live range read recovered all 14 plain binaries (217,109 bytes).
Thirteen are readable XML weather/lighting data. The remaining
common/data/timecycle/timecycle_mods_2.xml fails strict XML parsing at line 2,
column 2 because its comment begins `<! --`. No source repair or game change
was performed, and no assumption about the original game's parser was made.

The selected sources total 1,733 candidate definitions: 89 XML, 50 complete-root
PSO, 14 partial PSO, 1,117 encrypted, 459 missing binary readers, three complexity
limits and one invalid XML. update2's NG directory remains unavailable to this
plain-only tool. The directory comparison finds 253 possible base/update path
conflicts, including encrypted update versions of firingpatterns, movementtasks,
playerinfo and wantedtuning. These must not be treated as verified active base
definitions. Mount order and DLC selection remain unresolved; additional source
archives and nested archives are explicitly outside this default pass.

The tool makes known preparation stages automatic. It cannot infer the missing
GTA collision solver, driving integration, animation/task logic or original NPC
behavior merely from these tuning values. Those are implementation boundaries,
not successful operations hidden behind a preparation label. No original GTA
Play package or phone gameplay/performance/heat evidence was produced.
