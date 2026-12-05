# Third-party notices

The optional Mac RPF NG research reader/reference oracle follows the cipher
round expressions in CodeWalker.Core/GameFiles/Utils/GTACrypto.cs, carrying
Copyright(c) 2015 Neodymium and its per-file MIT permission. Full notice:
`jsnow/Bakery/RPF-NG-NOTICE.txt`. The sealed original reference and its hash are
recorded in `Reports/local/jsnow-bakery-20261110/rpf-reference-v1/`.
New resource/texture layout readers are independent project implementations;
primary layout references and exact versions remain in the private evidence.

External encrypted NG format data is a distinct educational research input,
not embedded project/app content or a commercial redistribution grant.
CodeWalker's Readme_Src.txt states educational use. The encrypted reference,
source terms, Neodymium component notices, and rpf-archive-rs public-domain
algorithm reference are sealed in `Reports/local/jsnow-bakery-20261110/ng-reference-v1/`.
No plaintext game key/table files are downloaded or saved. Commercial data
distribution remains unqualified; do not silently bundle the external reference
in HALLOW or publish it to Telegram. See `Docs/JSNOW-GTA-ASSET-DECODE.md`.

The optional JSNOW Phase 0 complete-game adapter uses the pinned
Quake-compatible engine libretro/tyrquake at
67db338ff4d27fdbcead61d4e54938d758ae62cb:
https://github.com/libretro/tyrquake/tree/67db338ff4d27fdbcead61d4e54938d758ae62cb.
Engine operation bodies used by the offline native gameplay baker retain
Id Software's GPL-2.0-or-later notice. The archive's original license, readmes,
source and bundled library notices remain in
`ThirdParty/downloads/jsnow-phase0-tyrquake/tyrquake-67db338ff4d27fdbcead61d4e54938d758ae62cb/`.
Dependencies retain their individual licenses. The libretro C interface is
embedded directly; the adapter does not require a RetroArch application.
New project adapters/checks use GPL-3.0-or-later where marked. Redistribution
must retain the component notices and provide the required corresponding source.

The actual free game is LibreQuake v0.09-beta, full:
https://github.com/lavenderdotpet/LibreQuake/releases/tag/v0.09-beta.
The ZIP is checked against the release's published SHA-256. It contains its own
models/textures/sounds under the supplied BSD-3-Clause notices. Its gameplay
program and generated replacement pop.lmp have separate GPL notices; the
release's qcsrc/world.qc expressly permits GPL version 2 or later:
https://github.com/lavenderdotpet/LibreQuake/blob/v0.09-beta/qcsrc/world.qc.
The native baker binds to the exact original progs.dat; it does not patch game
files. All supplied game/dependency/Freedoom credits and exception notices are
retained under
`ThirdParty/downloads/jsnow-phase0-tyrquake/librequake-full-v0.09-beta/full/id1/docs/`.
This private preparation uses no proprietary Quake PAK or distribution of GTA
or Wukong assets. Exact archive/file provenance is retained alongside the inputs.

JSNOW's optional offline Mac shader baker uses the existing DXMT AIR converter
at ca8a2516d819e7e1f366981825ad1f0d26f80fdd:
https://github.com/3Shain/dxmt (upstream). This checkout is the existing Madeira
fork: upstream code retains its original MIT license, while Madeira-authored
modifications/new files use GPL-3.0-or-later, as its README and LICENSE-MADEIRA.md
state. Those component notices and complete license texts remain in
`ThirdParty/downloads/madeira/research/dxmt/`. The applied source changes are
recorded in `ThirdParty/patches/dxmt-ios-local-d3d11.patch`; the build receipt
records the exact source/header inputs. The new wrapper uses GPL-3.0-or-later.
No DXMT/LLVM shader converter is linked into the isolated iPhone pixel proof.

The private Intel Mac LLVM15.0.7 headers/static libraries come from conda-forge
package llvmdev-15.0.7-h7001e86_1.conda, SHA-256
c409a29980a89955b9b4c14c473e372f16c280bee3678e7612baed493fbfe886.
Apache-2.0 WITH LLVM-exception license text, package/source metadata and
per-file checksum provenance remain in
`ThirdParty/downloads/jsnow-llvm15-mac/`. No package scripts are executed.

The unchanged shader fixture pair is extracted from the existing Wine-derived
`Tests/Fixtures/JitFreeWinePresentProcess.c`; its retained LGPL notice is
`PCGameRuntime/Fixtures/jit-free-wine-present/WINE-COPYING.LIB`. The generated
proof libraries correspond to those fixtures, not GTA or other commercial
game shaders.

JSNOW's optional Mac texture baker uses unmodified bcdec0.985 by Sergii Kudlai,
pinned at80859ed3b7afb1c527a2a99d70c61457bea72d0c:
https://github.com/iOrange/bcdec. The MIT license option is selected. Original
header, complete license and checksum provenance are retained in
`ThirdParty/Compat/bcdec/`. The bounded host adapter is original project code;
neither this decoder nor its Mac build is bundled into the iPhone app.

The baker also invokes ARM astcenc5.7.1 under Apache2.0. Its pinned private
installation retains the license and provenance alongside the executable in
`ThirdParty/downloads/astcenc-5.7.1/`.

Unicorn Engine: https://github.com/unicorn-engine/unicorn/tree/2.1.4

The optional Mac validation environment uses Unicorn 2.1.4, distributed
under GPL version 2 and its component licenses. The installed package's
license files must be retained with any redistribution. The engine is
downloaded into the ignored `.venv` directory; neither its binary nor
source is bundled into the iOS application.

Full upstream license texts are recorded in `ThirdParty/licenses/` by the
setup script. Corresponding source: the exact 2.1.4 tag above. No engine
patches are applied. All copyright and attribution information in the
upstream distribution remains intact.

The generated console fixture and PE producer are original project code.
GTA V and Rockstar trademarks belong to their respective owners. No
affiliation is implied and no GTA V assets are included.
