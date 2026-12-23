# HALLOW release review — current engineering handover

Updated 28 October 2026 by Codex. Read this document and [RESULTS.md](RESULTS.md).
It replaces the supplied brief as the working entry point. Original preserved
in [HANDOVER.original.md](HANDOVER.original.md); Downloads attachments unchanged.

## Mission and ownership

Preserve: install/open HALLOW → connect Telegram once → upload → icon → Play.
Target real AAA120 with minimal phone game computation/heat; GTA V first.
Current owner requirement: Telegram stores game/engine/save originals and must
execute all game instructions, physics and graphics. iPhone decodes/presents
media, sends controls and handles UI/networking, with a target at most10% phone
hardware use. No external HALLOW host substitution, customer PC/helper/USB/JIT,
paid resources or added hardware is authorized. Serverless is excluded. No
available Telegram PC-game execution environment has been identified. Actual
game120, phone workload, thermal and universal AAA guarantees are unqualified.

Codex is sole operator. First read /Users/syedkhaja/game/Docs/AGENT-COORDINATION.md.
One build at a time, max two jobs; inspect Reports/local/wine-pipeline.log and
processes. One iPhone operator. Never overwrite/re-sign/reinstall/uninstall
protected installed HALLOW local.PCGameRuntime or alter account/game/save data.
No paid resources, added hardware, secrets in logs or unrequested messages.

## Verified current state

- 37 archive files imported separately; original hashes recorded in IMPORT.json.
- Fixed Swift/Python parity/reassembly, bounded queues, hardware decode,
  ProMotion, lifecycle and misleading metrics. See RESULTS.md for full details.
- verification/final-v2/receipt.json: **PASS_COMPONENTS**, 23 Python tests,
  16 Swift tests, 62-case/5,466-packet ASan corpus, actual Mac hardware H.264/HEVC
  decode and complete unsigned iOS arm64 lab build pass.
- Mac fixture: 12 synthetic frames decoded per codec, zero errors, hardware
  property verified. Not a phone or physical-presentation measurement.
- Local software720p60 seeded-loss fixture: 594/600 decoded, 115 repairs.
  Observed59.968 decoded fps. Not GTA or120 qualification.
- Lab identity local.HaloReleaseLab, iOS17 minimum, SDK18.1, blank host by
  default, no game assets. Unsigned; not installed or phone-run.
- No real GTA frame, game input response/audio, phone120, load, thermal or
  motion-to-photon result. Do not relabel repeats/callbacks/submissions as games.

## Execution gate and next work

No available Telegram-hosted PC-game execution environment exists in this
project. The Mac/UHD617 is a development machine, not a substitute execution
provider. No added hardware/paid resources authorized. Do not ask that question again,
invent a host, repeat unchanged Serverless/Cocoon checks, restore49GB onto this
nearly full Mac or substitute another synthetic scene for game acceptance.

Telegram GTA and phone availability were verified27October: 199files,202parts,
48,861,697,255declaredBytes. All documents matched sizes/captions; two4096-byte
cloud headers matched phone samples. These are not whole-file hashes. Do not
request re-upload or infer missing Telegram games from incomplete old Mac files.
This isolated app cannot read protected HALLOW's private library container.

Retain managed GameStream/service/verified worker as the product baseline:
../HALLOW-120-PROGRESS.md, ../ACTIVE-EXECUTION-DECISION.md and
/Users/syedkhaja/game/Docs/HALLOW-PRODUCT-FLOW.md. Authenticated sessions,
H.264/Opus/audio and controls already exist there separately, not yet deployed
against a live game host. These components do not authorize external execution.
Supplied custom UDP lab still lacks game OS/controller injection, audio and
authentication/encryption. Its `host/fetch_game_from_telegram.py` now delegates
to Scripts/restore_hallow_saved_game.py in the containing HALLOW repository.
It requires an exact Saved Messages manifest and defaults to offline planning.
The shared verified preparer handles explicit restores in an owned workspace;
73service controls pass, including12new loader controls. Actual GTA metadata
199files/202parts passes offline and all202 exact document bindings pass a live
read-only account check. No real game payload was downloaded. See
/Users/syedkhaja/game/Reports/local/hallow-saved-restore-20261028/RESULTS.md.
Legacy manifests lack upload-time hashes; first download anchors future checks.
A bot token does not grant GPU compute or Serverless access.

With an execution environment satisfying the owner requirement: verify the
authorized GTA installation/runtime and real game
simulation/render/encode first; then authenticated live game media and controls
on iPhone; then distinct120-FPS pacing, physical latency and long-session power/
thermal acceptance. Preserve accounts/originals/saves. No need to change the
installed app before an executable game source exists.

## Reproduction

Working directory:
/Users/syedkhaja/game/Reports/local/webkit-memory-20261014/game 2/halo-release-20261028

Python3.13 isolated .venv: av==18.0.0, numpy==2.2.6. Official binary-wheel
provenance in verification/dependencies.json; no global Python changes.
Review archive excludes .venv, wheels, apps and compiled artifacts.

    .venv/bin/python -m unittest test_halo test_protocol_hardened -v
    xcrun swift test --scratch-path verification/swift-build --jobs 2
    .venv/bin/python Tools/verify_release.py --output verification/recheck-UNIQUE
    .venv/bin/python Tools/build_ios.py --output verification/app-UNIQUE

Choose new output names; scripts never sign/install and expect this coordinated
repository. verify_release.py reuses ASan evidence only if assembler/generator
inputs and binary/corpus hashes match. Artifact is omitted from source archive.
To regenerate sequentially:

    .venv/bin/python Tools/make_wire_corpus.py verification/packet-corpus.json
    xcrun swiftc -parse-as-library -swift-version 5 -O -sanitize=address -num-threads 2 -target x86_64-apple-macos13.0 ios/HaloProtocol.swift ios/HaloReassembler.swift Tools/wire_probe.swift -o verification/wire-probe-asan
    ASAN_OPTIONS=detect_leaks=0 verification/wire-probe-asan verification/packet-corpus.json

Historical corpus receipt binds its original binary. New compilation needs a
fresh receipt; do not overwrite old hashes or claim final-v2 certifies it.

| File | Purpose |
|---|---|
| RESULTS.md | Changes, exact results, raw links and remaining work |
| AUDIT.md | Corrected/open findings |
| IMPORT.json, HANDOVER.original.md | Original provenance and brief |
| halo_stream/, ios/ | Python host components and corrected native lab receiver |
| Package.swift, Tests/, test_protocol_hardened.py | Native/Python regressions |
| Tools/make_wire_corpus.py, wire_probe.swift | Native ASan/Python comparisons |
| Tools/make_media_fixture.py, receiver_probe.swift | Actual Mac hardware decode |
| Tools/build_ios.py, verify_release.py | Unsigned build and sequential checks |
| verification/final-v2/ | Successful source-bound results; no phone/game test |
| Other supplied briefs/JSON/probes/host tools | Historical estimates/local tests |

New archive is a reviewed source/evidence package, not a complete deployed
service, game installation, signed iOS release or finished GTA120 product.
The existing review archive is an earlier immutable snapshot. The loader and
scope corrections above are a subsequent working-tree change with separate
storage receipts; earlier media/build receipts do not qualify the new loader.
