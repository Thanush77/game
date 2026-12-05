# Android GTA V inspection — 2026-09-27

The connected phone was accessed through USB MTP. No phone files were
changed, and no game executable, installer or launcher was run. The search
was limited to GTA matches in the shared `Download` folder.

| Found item | Observed contents |
|---|---|
| `Grand Theft Auto V [DODI Repack]` | One visible file, `data1.doi`, 30,534,330,031 bytes. No installed `GTA5.exe` or installer was visible in this folder. |
| `GTA-V-SteamRIP.com.rar` | RAR5 archive, 127,267,058,000 bytes (127.27 GB / 118.53 GiB). Its quick-open index includes Windows GTA V files. |

The archive index includes `Grand Theft Auto V/GTA5.exe`, `common.rpf`,
97 entries under `update/` and 57 under `x64/`. Its 219 cached headers
describe approximately 127.89 GB of unpacked files. Quick-open indexes can
omit entries: this is an indexed size, not a complete inventory or an
integrity check. The Mac had about 99 GiB available during inspection,
which is insufficient to extract even the indexed files in full.

## Executable inspection

Only 43,855,533 archive bytes were fetched: the initial header range, the
quick-open range, and one independently compressed executable block.
The actual executable header matched the cached header. Bounded local
decompression produced 49,183,352 bytes and passed the entry's CRC32.
These checks establish consistency with this archive, not authenticity.

| Property | Measured result |
|---|---|
| Entry | `Grand Theft Auto V/GTA5.exe` |
| Format / architecture | PE32+ / x86-64, Windows GUI subsystem |
| Embedded file and product version | `1.0.3751.0`, validated `VS_VERSION_INFO` structure in `.rsrc` |
| SHA-256 | `17e47c790251572a4a19fe4130bb656b8c34d8eb597556193eb2e4aac9246727` |
| Image / sections | 67,086,336 bytes / 11 sections |
| Static imports | 447 imports across 33 case-insensitive DLL names |
| TLS / relocation directories | Both present |
| Execution | Not attempted |

The existing Swift PE inspector successfully parsed the executable. Its
imports require Windows threads, processes, memory management, exception
handling, filesystem and registry APIs; USER32/GDI; DirectSound, Bink and
Media Foundation; DirectInput/XInput; networking and cryptographic APIs.
The binary also contains D3D11/DXGI/D3D10.1/D3D9/D3D12 strings. These are
static hints; they do not prove which renderer runs or that every named
API is required on every launch. The exact edition has not been
independently authenticated.

## Consequences for the iPhone runtime

This provides a concrete Windows executable and dependency profile for
planning and static inspection. It does not clear any game-execution gate.
The small conformance loader does not implement TLS, and the app still
has no integrated x86-64 engine, Windows compatibility backend, Windows
graphics translator or complete audio/input/launcher path. No build of
this game has booted on the iPhone or simulator.

The app currently imports an extracted installation folder. It cannot
directly play this `.rar` archive or the `.doi` repack data file. A complete
installation and a working compatibility runtime remain necessary.

The next runtime work should validate a supported CPU backend on ARM64,
then Windows DLL loading/TLS/threading and the existing GUI/D3D conformance
ladder. Do not replace missing Windows subsystems with game-specific
success stubs or weaken loader checks to make this executable appear ready.

## Reproduction and tool boundaries

- `Scripts/inspect_android_mtp.c` uses read-only libmtp APIs. It lists GTA
  matches in Downloads, resolves explicit GTA paths within that folder,
  and reads ranges capped at 64 MiB. It opens the device without a whole
  storage cache and has no device mutation operations.
- `Scripts/inspect_rar5_headers.py` validates RAR5 metadata CRCs and parses
  an uncompressed quick-open record using the [published RAR5 format](https://www.rarlab.com/technote.htm).
  It does not extract or execute payloads.
- `Scripts/extract_inspection_entry.py` compares actual and cached headers,
  rejects solid/encrypted/split/redirected entries, limits output to the
  declared size (at most 64 MiB), limits CPU/time, and validates size and
  CRC after extraction. It invokes the existing Homebrew libarchive 3.8.1.
- macOS's older libarchive 3.5.3 produced an invalid oversized result during
  the initial attempt. That result was rejected and deleted. It was never
  treated as a valid executable. The reusable helper requires the tested
  newer tool and applies output limits before decompression.
- Device logs, game bytes and byte-range copies remain in ignored
  `Reports/local/`. The [shareable result](../Reports/android-gta-inspection.json)
  contains selected metadata only; it excludes serial numbers and unrelated
  phone filenames.

The iOS app does not embed any of these host tools or copied game files.
