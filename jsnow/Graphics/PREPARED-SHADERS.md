# Prepared DirectX shaders

`PreparedShaders.mm` exposes a bounded native DXBC vertex/pixel preparation API.
It uses the existing pinned DXMT SM50 converter and LLVM 15 iOS compiler inputs;
their object, archive and dependency hashes are verified by
`Scripts/build_jsnow_prepared_shaders_ios.py`. This reuses licensed open-source
compiler code. The DXMT and Wine fixture licences accompany the diagnostic.

`jn_shader_prepare` validates DXBC chunk extents and shader stage, converts the
shader to a Metal library, and asks the real Metal device to load the function
with the expected stage. The caller releases returned storage with
`jn_shader_release`. The wrapper catches compiler exceptions and owns native
compiler resources with RAII. This is not a sandbox for arbitrary hostile shader
programs; only the checked, unchanged fixture bytecode has device evidence.

The cache key binds source bytecode, paired vertex bytecode, stage, sample mask,
UNORM mask, compiler-input identity, target version, physical Metal device and OS.
Changing converter arguments or record semantics requires a schema/key change.
Each atomically published record binds library bytes and reflection with a
SHA-256 checksum. Reuse verifies that checksum and loads the Metal function again.
Owned directory/file checks and bounded reads reject invalid cache records.
Corruption is reported as an error; it is not silently accepted as a cache hit.

`PreparedShaderChecks.mm` prepares the unchanged DXBC arrays from the existing
Wine-derived presentation fixture. It checks byte-identical reuse, a distinct
pipeline-variant key, malformed/stage rejection and own-record corruption. It
renders a triangle twice on the actual GPU with different constant-buffer data
and compares center/corner readback pixels. These are two offscreen test frames,
not an FPS benchmark, a game, or a Windows D3D11 process.

The first physical run passed with diagnostic build 20261102103658; raw report:
`Reports/local/jsnow-m4-20261102/shader-device-first.json`. Updated build
20261102104018 records debugger state before/after and passes in fresh phone
processes19481/19491 with persistent cache hits and actual GPU checks. Raw reports
are shader-device-v2-first.json and shader-device-v2-second.json in the same
folder. M4 subsequently connects actual prepared Windows calls and96verified
draws; see PREPARED-D3D11.md. Main HALLOW was not changed. General upload-time
shader discovery, all shader stages, DXIL, full
pipeline variants, the prepared Windows graphics bridge and Play integration
remain work ahead.
