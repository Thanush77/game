# JSNOW weighted collation adaptation

PreparedCollation.inc adapts comparison routines from Wine dlls/kernelbase/locale.c,
under LGPL2.1-or-later, preserving its copyright header. Exact corresponding
upstream source remains at ThirdParty/downloads/madeira/wine/dlls/kernelbase/locale.c.
Local changes: pinned typed data; bounded lengths/workspace; memory failure
propagation; explicit UTF-16 comparison; immutable locale/sort model; no host
Windows/NLS/registry calls. Retain this notice, license texts, generator and
corresponding source with distribution. This experiment does not distribute a game.
Derived data comes from the existing Wine-generated nls/locale.nls and
nls/sortdefault.nls. The separately retrieved Microsoft sorting reference is
research input; it is not embedded verbatim. Retain upstream data provenance.
