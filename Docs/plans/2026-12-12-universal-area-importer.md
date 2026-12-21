# Universal Area Importer Implementation Plan

> **For agentic workers:** Use the existing project workspace and execute the independent tasks below. User has already delegated implementation decisions and asked to continue without another approval round. Preserve unrelated changes; no commits, pushes, phone operations or concurrent heavy builds.

**Goal:** Standard game/mod-tool exports become a self-contained ready-to-bake area with an automatic conservative walking route.

**Architecture:** Authorized archive/export adapters produce ordinary files. A bounded standard-format importer normalizes static geometry/materials/textures to area.glb. A geometry-only route generator and coordinator emit route.json, area.json and a hash-bound import report consumable by the existing scene bakery.

**Tech Stack:** Python 3.10+, NumPy, Pillow, pinned Trimesh; optional explicitly selected external converters/exporters, never a shell. Existing scene_bake.py remains the downstream consumer.

**Spec:** User's 12 December request for glTF/GLB, OBJ, PLY, conditional FBX, DDS/TGA/PNG, automatic routes, and archive support. This document records the concrete interpretation and interfaces.

## Global Constraints

- Standard exported static scenes, not automatic reconstruction of a closed game's rules. Never enable GTA Play or performance/thermal qualification.
- Built-in glTF/GLB, OBJ and mesh PLY; FBX only through an available explicitly selected converter. Unsupported features must be reported, never silently labelled equivalent.
- DDS/TGA/PNG decode through Pillow; normalize embedded images to a self-contained GLB. Missing/corrupt/ambiguous resources stop.
- Canonical output is metres, +Y up. glTF uses its standard units; other formats default to metres/+Y with the assumption recorded; generic CLI overrides are allowed.
- Default import bounds: 256 MiB input files, 1,000,000 triangles, 3,000,000 vertices. No network resource fetching, asset-supplied executable commands, outside-root reads, links or path traversal.
- Password-protected ZIP with a supplied password is supported; no password recovery. Proprietary/other protected archives need an explicitly configured authorized export tool. No DRM/protection bypass.
- Tool argv uses only explicit trusted configuration and input/output placeholders. No shell; timeout; output revalidated as untrusted data. Credentials are not arguments, reports or logs.
- All original files remain unchanged. Publish a fresh output directory only after every required stage succeeds; preserve existing destinations on rejection.
- Automatic routes are diagnostic bakery paths, not navigation/controller/gameplay equivalence. Unsupported/no-safe-floor cases stop instead of creating a flying route.
- No universal AAA, max-quality, 120 FPS, <=10% workload or five-hour heat claim follows from import success.

## Review Focus

1. Embedded/relative/absolute/network references must not escape the export root or silently become missing-texture fallback.
2. Walls, low ceilings, holes and disconnected/multiple floors must not create an unsafe straight walking route.
3. Archive traversal, duplicate names, links, password failures, decompression limits and tool outputs must reject before publication.
4. Mixed formats/materials must retain source transforms, textures and provenance; unavailable FBX converters must fail explicitly.
5. Any failure must leave input bytes and existing output untouched; a valid area must enter the actual bakery without hand-written route data.

### Task 1: Bounded source adapter

**Files:** `jsnow/Bakery/area_sources.py`, `Tests/test_area_sources.py`.

**Interface:** `stage_source(source: Path, destination: Path, *, password: bytes | None = None, exporter: Path | None = None, max_bytes: int = 268435456, max_files: int = 20000) -> dict`. Destination is a fresh private directory. Directory/model sources may be staged by a bounded regular-file copy. ZIP members are streamed with independent actual byte limits and password supplied in memory. An explicit exporter JSON contains `executable`, `arguments` (tokens with `{input}`/`{output}`), optional `timeoutSeconds`; only a directly selected adapter is executed. Returns `root` and source/protection/adapter provenance without credential values.

- [ ] Write/run negative tests first, then implement actual directory/ZIP/tool paths.
- [ ] Check symlinks/traversal/duplicate or conflicting paths, limits, wrong/missing passwords and tool failures.
- [ ] Preserve unsupported/protected errors without bypass/fallback.

### Task 2: Standard scene normalization

**Files:** `jsnow/Bakery/area_formats.py`, `Tests/test_area_formats.py`, `jsnow/Bakery/requirements-area-importer.txt`.

**Interface:** `normalize_exports(source: Path, output: Path, *, up_axis='y', metres_per_unit=1.0, converter: Path | None=None, max_bytes=268435456, max_triangles=1000000, max_vertices=3000000) -> dict`. Source is an exported model or directory. Output is an existing empty directory. Writes `area.glb`, returns world-space canonical `vertices` (N,3 float64), `faces` (M,3 integer), and JSON-compatible `report`. Prefer area.glb/area.gltf in directories; otherwise combine standard scenes in their shared exported coordinates. Converter is an explicit adapter JSON using the same executable/arguments placeholders, yielding a standard scene for FBX.

- [ ] Observe failing tests, then use the pinned standard importer with a root-confined resolver and resource preflight.
- [ ] Preserve instances/transforms, indices, supported materials/UV/images; convert DDS/TGA/PNG to decodable embedded images.
- [ ] Reject malformed/empty/nonfinite/over-budget geometry and missing/ambiguous/external resources.
- [ ] Test literal transforms, texture pixels, GLB, OBJ/MTL, ASCII/binary PLY and converter-needed behavior. Converter-contract fixtures are not real-FBX evidence.
- [ ] Record renderer/material/animation limitations and coordinate assumptions separately from bake-input readiness.

### Task 3: Automatic route

**Files:** `jsnow/Bakery/area_route.py`, `Tests/test_area_route.py`.

**Interface:** `automatic_route(vertices, faces, *, step=0.75, eye_height=1.65, radius=0.25, clearance=1.8, max_nodes=20000, max_route_metres=120.0) -> (route: dict, report: dict)`. Vertices are canonical metres/+Y; route matches scene_bake points with pos/yaw/mode walk/speed 1.6. Inputs are immutable. Returns >=2 moving points in the largest safe connected sampled component, with deterministic ordering and honest selected/omitted coverage.

- [ ] Write/run flat floor, intervening wall, low ceiling, hole, disconnected/multiple floors, deterministic and invalid/budget cases first.
- [ ] Sample support heights and conservative body clearance, build only checked neighbor edges, choose a bounded connected walk. Verify between samples so thin walls cannot disappear.
- [ ] Stop on no valid moving route; never invent unsupported geometry or jump between components.

### Task 4: Coordinator and real bakery integration

**Files:** `Scripts/import_hallow_area.py`, `Tests/test_hallow_universal_import.py`, `Docs/HALLOW-UNIVERSAL-IMPORTER.md`, update interface/preparation/Codex coordination docs.

**Interface:** CLI `python Scripts/import_hallow_area.py SOURCE --output AREA [--archive-password-file FILE] [--exporter CONFIG] [--converter CONFIG] [--up-axis x|y|z] [--metres-per-unit N] [--route-step N]`. Uses tasks 1-3, private sibling staging, deterministic source/output hashes and atomic fresh-directory publication. Optional JSON/XML rule exports are retained as data with behaviorImplemented=false, never executed.

- [ ] Observe failure for missing importer, then implement pipeline and precise errors.
- [ ] End-to-end official-style export fixture -> automatic area -> actual `scene_bake.import_area`; assert literal world geometry, texture pixels, nonstationary route and preserved sources.
- [ ] Exercise archive and authorized-exporter entry points, plus failure atomicity and credential non-disclosure.
- [ ] Run relevant existing scene/route/source tests and one source-bound existing open scene. Keep baking/gameplay/performance gates separate.
- [ ] Fresh read-only review, fix material findings, record exact tests/evidence and release the build lane.

## Decisions

Use established standard-format parsing instead of writing competing proprietary game readers. Do not add a new rendering engine. External converters/export tools are optional preparation adapters, not runtime phone helpers. Keep work in the existing dirty feature branch at the user's request; no worktree migration or repository-wide cleanup.
