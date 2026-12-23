# JSNOW pinned case-mapping data

PreparedCasingData.inc contains sparse Unicode case-mapping data generated from
the existing Wine nls/sortdefault.nls. Retain Wine's data/source provenance and
LGPL2.1-or-later licence texts and corresponding producer/consumer source with
distribution, as for ThirdParty/licenses/jsnow-collation/NOTICE.md.

The independent implementation is in PreparedCasing.inc and PreparedMapString.inc;
the original generator is Scripts/build_jsnow_casing_data.py. The source pack,
Wine dlls/kernelbase/locale.c, tools/make_unicode and tools/winedump/nls.c remain
under ThirdParty/downloads/madeira/wine/. Licence texts are Wine/LICENSE and
Wine/COPYING.LIB. No Microsoft implementation or game content is embedded.

This is an immutable, version-pinned NLS environment. Data agreement does not
establish behavior for every Windows version, every LCMapStringEx mode or GTA
gameplay. The independent raw reader and owned SDK tests retain that distinction.
