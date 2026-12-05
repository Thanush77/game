# Larger owned PE preparation

Use `PreparePE.py --large-image` for a bounded128MiB input/mapped-image profile.
The default remains16MiB. This extends input handling, not general Windows or
AAA compatibility. No game executable, DRM, anti-cheat or signature bytes are
patched/removed in the input file. Import resolution changes only the working
image as part of normal compatibility-layer initialization.

Implemented handling includes larger relocation/unwind tables, validated chained
unwind metadata, more import descriptors, long decorated names, unaligned import
cells, and retained unresolved ordinal identities. Import data in an RX section
is explicitly excluded from instruction discovery. Overlaps, cycles, invalid
file/image extents and malformed ordinals still reject. Certificate records use
file offsets rather than RVAs; structural parsing does not verify Authenticode
trust. Runtime exception dispatch and ordinal module resolution remain absent.

The profile writes `PreparedOriginal.bin` and `PreparedImage.bin` as exact byte
blobs plus `PreparedImage.S`. Native assembler `.incbin` avoids giant generated
C integer arrays. The manifest seals both assembly and binary assets; the iOS
builder validates assets and includes their hashes in assembly-object reuse.
Assemble from the preparation directory or pass `-Wa,-I<prepared-directory>`.
The same two immutable arrays are exposed through the existing native runtime ABI.

For incremental real-title work, `--entry-startup --partial` limits initial
static roots to the entrypoint and TLS callbacks. Directly discovered paths are
still validated/translated normally; unknown indirect targets and unsupported
instructions stop. This option explicitly marks the manifest `entryStartupOnly`;
it is not full-program preparation or a gameplay-ready package. It cannot be
used without `--partial`. No interpreter or runtime code generation is added.

Your existing GTA5.exe now passes metadata admission:46,263,280file bytes,
63,526,912mapped bytes,445imports in33libraries including40ordinal imports,
183,566relocations and89,582unwind entries. Source/input hashes and original
certificate identity are in `Reports/local/jsnow-m6-20261105/gta-pe-metadata-v4.json`.
This result is parsing only. It does not establish a functioning launcher,
runtime services, game frames, FPS or thermals. The earlier failures are retained.

The actual GTA entry/TLS-only startup slice has now compiled into an ARM64 iOS
archive:40instructions with3explicit unsupported stops. Receipt/source hashes,
original input identity, exact commands and archive hash are in
`Reports/local/jsnow-m6-20261105/gta-entry-v3/receipt.json`. No GTA code was run.
SSE MOVUPD was added after startup discovery and checked against Intel hardware;
`movupd-v1/receipt.json`. This is a small partial startup, not a translated game.

Focused corruption checks and actual ARM64 iOS assembly-object compilation are
recorded in `Reports/local/jsnow-m6-20261105/large-image-v2/receipt.json`.
The linked host check reads emitted original/mapped arrays rather than just
comparing the source files. No game or phone was executed by these checks.

Format reference: [Microsoft PE/COFF specification](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format).
