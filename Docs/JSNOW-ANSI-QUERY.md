# GTA startup: the configured Windows text code page

9November2026. Original GTA passed its reached context helper and stopped at
the real GetACP import at0x14180ff71. This is startup on the Mac for one-time
preparation, not initialized graphics, a GTA frame or an iPhone game run.

## Contract implemented

Microsoft defines [GetACP](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-getacp)
as a no-argument UINT query of the Windows system ANSI code-page identifier.
JSNOW models this through its explicit process profile. The existing owner
profile selects1252before execution; the same field already drives CP_ACP in
[WideCharToMultiByte](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-widechartomultibyte).
The query returns that field, without inheriting this Mac's locale. It does not
perform a conversion, create computing power or provide general locale support.

Unknown configuration stays an explicit unsupported service, without a fabricated
query result. Configuration still admits only1252before process activation;
other pages and late changes remain rejected. No new profile or lookup fallback
is introduced. A foreign session cannot borrow another owner's profile.

## Reached availability query

The completed query replay next reaches IsValidCodePage(1252)at0x1418105b6.
Microsoft's [IsValidCodePage contract](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-isvalidcodepage)
defines validity by installed availability; its [identifier table](https://learn.microsoft.com/en-us/windows/win32/intl/code-page-identifiers)
identifies1252as Windows Western European. The new narrow implementation
recognizes only this established profile and this UINT argument. It returns
Win32 BOOL1for that supported availability question. This is not an always-true
stub and does not imply complete conversion/locale support. Every other page
or absent profile stops; unimplemented pages are not declared invalid and cannot
select a false-result game fallback. Export73is appended without renumbering.

code-page-v1/receipt.json qualifies1source-built Windows PE/4direct and worker/
10rejection cases at each sanitized O1/O3mode. Imported and resolved queries
use the page returned by GetACP. Direct cases check UINT truncation of upper
argument garbage, unrelated CPU/error preservation and the serialized worker.
Unknown0/1/437/65001/UINT_MAXqueries, unknown/invalid/late configuration and
foreign state reject without returning false success. The conversion/error
regressions and core guards remain passing; partial ARM64 compilation is not
a full app or physical-iPhone result.

The first code-page startup launcher failed before execution on a missing
built-object key in an all-reused receipt. A repeated output name also rejected.
The retained gta-code-page-startup-v1/receipt.json records this. The launcher
now follows sealed reused objects and the original phase-proof binary path;
gta-code-page-startup-v2 subsequently completes native execution and reaches
GetCPInfo. Its raw receipt preserves the older comparator's cookie-residual
error; the sealed report-recovery-v1 and verified-receipt.json prove that one
residual using captured clock-derived cookies and saved stack words. No raw
result is rewritten or native run repeated for this recovery.

The reached metadata service is qualified separately in cpinfo-v2. The actual
gta-cpinfo-startup-v1 replay then returns 1 and captures all 18 defined fields
at 0x7000fea0. It next stops on stale prepared bytes at the original memory-fill
routine 0x1417fa3d0. Original image/entry/guards/profile/limits stay unchanged;
these are startup boundaries, not completed game initialization or gameplay.

Export72is appended, preserving all existing builtin ordinals. Imported and
GetProcAddress-resolved calls use the same backend service. The restricted
serialized worker can read the shared process profile. This implementation
changes only RAX to the zero-extended UINT and preserves other CPU state and
the calling thread's error cell. Preservation is our implementation behavior,
not a claim that Windows specifies every volatile register's value after a call.

The existing converter still implements only its qualified ASCII1252subset.
Reporting page1252does not silently broaden that conversion subset. The reached
GetCPInfo service has its separate evidence. GetOEMCP and other unreached
services are not added speculatively.

## Evidence

Root: Reports/local/jsnow-gta-intake-20261109/.

| Receipt | Observed scope |
|---|---|
| gta-context-helper-startup-v1/receipt.json |715.270s,14,500,577,417native-budget units/115API dispatches; helper returns, then the unaccepted GetACP route |
| context-helper-transition-v1.json |108prior backend records/34states,66new units/four dispatches; five changed-evidence controls reject |
| ansi-query-before-v1/manifest.json | Exact prior Win32 source and actual boundary sealed before modification |
| ansi-query-v1/receipt.json | Source-built Windows PE imported/resolved query and conversion, four direct/worker and five rejection cases per sanitized O1/O3mode |

The PE gets1252by both routes, converts AB plus its terminator through the
returned page, preserves the final output sentinel and retains a nonzero error
value. Direct cases check junk register/stack values, all CPU bytes except RAX,
and the existing serialized worker. Rejections cover unknown configuration,
invalid/late profile changes and a foreign session. Existing14PE/7configuration/
31direct conversion cases and7PE/9direct/5rejection error cases pass at each
sanitized mode. Five unchanged core guards pass. A partial ARM64 archive compiles;
it is not a signed app, deployment or phone performance measurement.

The actual stopped stack contains a context at0x7000fec0: pointers
0x141e7df80,0x141e7da80,0x72001000at offsets0/8/16and flag1at offset24.
Its return to the original caller is observed. The initial file-image pointers
did not prove which runtime branches would run; no speculative locale update
helper is claimed executed. Three new backend records show GetLastError,
FlsGetValue(1)and SetLastError(0). The rejected GetACP was not invoked and has
no invented backend record. Register slots at its call are not arguments.

gta-ansi-query-startup-v1 completes772.384s,14,500,577,722native-budget units/
120API dispatches. Original GetACP returns1252at0x14180ff71, matching the
owner-selected conversion profile and preserving LastError0. Subsequent real
HeapAlloc(552)returns0x72002000; GetLastError/FlsGetValue/SetLastError pass.
The next actual stop is IsValidCodePage(1252)at0x1418105b6.
ansi-query-transition-v1.json compares111prior backend records/34states and
rejects five altered handled/page/profile/context/skip controls. It retains
the original executable/image, all generated byte/execute guards, copied
harness, owner profile and18b/1485s/1500s bounds. This is genuine startup
coverage of the added service, not completed initialization or graphics.
Initialization, graphics, first scene, complete bake/private upload, iPhone
gameplay,120FPS/max-setting/10%and five-hour qualification remain separate.

Reproduce sequentially on the free sole lane with fresh output directories:

```sh
python3 Scripts/check_jsnow_ansi_query.py \
  --output Reports/local/jsnow-gta-intake-20261109/ansi-query-NEXT
python3 Scripts/run_jsnow_ansi_query_startup.py \
  --checks Reports/local/jsnow-gta-intake-20261109/ansi-query-NEXT/receipt.json \
  --output Reports/local/jsnow-gta-intake-20261109/gta-ansi-query-startup-NEXT
```

The retained before-snapshot and captured boundary must still bind exactly.
After subsequent runtime changes, use their frozen sources or a new qualified
continuation; never overwrite old evidence to make these commands appear current.
