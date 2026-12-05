# GTA's next text-mapping requirement

8 November 2026. GTA's preceding prepared startup trace asks for the address of
LCMapStringEx at 0x141816d92. The new original replay passes that lookup and
reaches GetCurrentPackageId at 0x141816db0. Neither function body has yet run
in that trace. The implemented mapping service
provides real bounded uppercase/lowercase conversion; it does not merely return
a callable address or pretend to implement other transformations.

The [Microsoft contract](https://learn.microsoft.com/en-us/windows/win32/api/winnls/nf-winnls-lcmapstringex)
defines nine arguments, UTF-16 character counts for mapping and byte counts for
sort keys. Any negative source count requests terminated input; a zero output
capacity requests the required size. TITLECASE is valid but remains unsupported
here. These distinctions are preserved rather than borrowed from comparison.

The engine uses six immutable case maps from the existing pinned Wine
sortdefault.nls, with no host locale or host Unicode casing call. Its 40,040 raw
case-table bytes expand into 8,942 sparse nonidentity mappings (71,760 typed bytes).
Standard mapping deliberately differs from linguistic mapping: dotted/dotless I
and final sigma are not interchangeable in filesystem casing. Linguistic mode
uses the existing qualified sort identity, including its two Turkic GUIDs;
locale names are not guessed from prefixes. Valid surrogate pairs map together;
isolated surrogate units stay unchanged. Byte reversal applies after mapping.
The original generator, independent reader, source pack and provenance remain
available; see ThirdParty/licenses/jsnow-casing/NOTICE.md.

The guest adapter reads all five stack-resident arguments at full pointer width.
It snapshots source text, includes the NUL only when supplied or requested by a
negative count, preflights output permissions and publishes only a complete
result. Plain uppercase/lowercase can share the exact source/output address.
Partially overlapping buffers and unqualified in-place modifiers stop explicitly.
Success preserves LastError; invalid parameters/flags and short buffers return
the actual modeled error. Memory-access failures remain precise runtime stops.
Nonzero version/sort handles and valid unimplemented transformations stop
unsupported. Reserved pointers follow the documented NULL rule; no claim is
made that all Windows versions validate arguments in this same order.

Evidence under Reports/local/jsnow-m6-20261108/:

- lcmap-core-v2: O1/O3 ASan/UBSan/Werror independently decode the raw NLS trie
  and match 6,684,672 scalar and 2,700 GUID-selector cases per build; flags, overlap,
  limits, queries and rejected writes retain sentinels.
- lcmap-research-v1/casing-data-v2.json: separate Python raw traversal matches
  every sparse pair and selector; 20 malformed-data/UTF-16 checks pass. The first
  rejected run is preserved in lcmap-data-tests-v1: its reader failed to convert
  mutated bytearrays to immutable bytes before UUID decoding. That harness error
  is corrected without changing runtime data or loosening any table bounds.
- lcmap-sdk-v1: two real SDK-built Windows calling paths (import and resolved
  function pointer), 109 successful/error/query cases, 49 explicit stops and six
  direct stack-boundary checks per O1/O3. Three affected existing SDK regressions
  pass. 63 prior exported entries remain unchanged; LCMapStringEx is ordinal 64,
  RVA 0x13f0. A real ARM64 iOS archive compiles; it is not a signed gameplay app.

The completed original replay is separate: gta-lcmap-startup-v1 resolves the
actual lookup to 0x760013f0 and stops at GetCurrentPackageId. It records
14,500,575,594 native-budget units, zero interpreted, 62 API attempts and
16,100 units after the unchanged original rewrite boundary. Complete baseline
and first-write snapshots match. lcmap-transition-v1.json separately checks all
60 preceding API records, captured clock/cookie differences, defined flags and
the actual return token on the guest stack. Neither lookup is a body invocation.
These checks establish trace consistency, not an independent Windows oracle.

These oracles establish the pinned compatibility environment, not every Windows
version's NLS behavior. No live Windows oracle or original GTA mapping body is
established by fixtures.
No original game bytes, security boundary, instruction ceiling or allocation
budget changed. Actual gameplay, 10% CPU/GPU, 120 FPS/max-settings and five-hour heat
remain unqualified. The creator will reconnect the phone later.
