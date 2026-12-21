# W3Import: reading the player's own Witcher 3 on the phone

HALLOW must turn the player's own copy of The Witcher 3 into its stored-view format without a Windows PC. This folder holds
the readers, written so they build for iOS (plain C/C++, system zlib, no Boost) and are tested on Linux.

| Part | Files | State (8 Dec 2026) |
|---|---|---|
| GOG installer (Inno Setup: setup_*.exe + -N.bin) | w3_inno.h/.cpp, ThirdParty/innoextract (headers), ThirdParty/lzma | Tested on a real Inno Setup 6.3.0 installer (Git for Windows 2.47.1, 6,408 files, 340.8 MB): every file extracted, every SHA-1 matched, 6.4 s on the cloud CPU. Not yet tested: GOG Galaxy split files, multi-part .bin installers, LZMA2 chunks (no such installer in hand). Not supported: password-protected installers, old GOG installers whose .bin files are RAR archives. |
| Game archives (.bundle, "POTATO70") | w3_bundle.h/.cpp, ThirdParty/doboz | Tested on synthetic bundles for all five codecs (stored, zlib, Snappy, Doboz, LZ4, LZ4HC): 24 entries, 0 failures; damaged input refused. Not yet tested on a real Witcher 3 bundle. Which checksum the TOC uses (CRC32 or CRC32C) is reported, not enforced. |
| Game files inside the bundles (CR2W: meshes, textures, levels) | w3_cr2w.h/.cpp | Structure only: header, names, imports, exports, the property list of an object. Tested on a synthetic file and on all 446 truncations of it (refused or read safely, under AddressSanitizer). Not yet tested on a real file. Values (meshes, textures) are not decoded yet. |
| Phone with little space | w3_inno_set_slice_events | The importer can wait for each installer part and delete it once read. Written, not tested (no multi-part installer in hand). |

## Third-party code

- `ThirdParty/innoextract`: innoextract by Daniel Scharrer, zlib licence (LICENSE kept), revision 6e9e34ed (6 Feb 2025).
  Altered: setup/, crypto/, loader/ are used as they are; util/log, output, console, time, unique_ptr, encoding,
  test, enum, stream/chunk, stream/file and stream/block are replaced or cut down (each altered file says so at its top);
  stream/types.cpp holds operators taken from stream/chunk.cpp and stream/file.cpp. `shim/` stands in for the few Boost
  pieces the kept code uses. Decryption is not included.
- `ThirdParty/doboz`: Doboz by Attila T. Áfra, zlib licence, decompressor only, unmodified (revision d03e0f9c).
- `ThirdParty/lzma`: LZMA SDK decoder by Igor Pavlov (ip7z/7zip, C/), public domain, unmodified.

## Tests

    python3 tests/make_bundles.py /tmp/w3t DOBOZ_COMPRESSOR      # test vectors (the Doboz compressor is test-only)
    g++ -std=c++17 tests/test_bundle.cpp w3_bundle.cpp ThirdParty/doboz/Decompressor.cpp -lz -o test_bundle && ./test_bundle /tmp/w3t
    # installer: build tests/inno_list.cpp with w3_inno.cpp, ThirdParty/innoextract/{setup,util,crypto,loader,stream}/*.cpp,
    # ThirdParty/lzma/Lzma*Dec.c (-I ThirdParty/innoextract -I shim -I ThirdParty/lzma -lz [-DW3_HAVE_BZIP2=1 -lbz2])
    ./inno_list setup.exe OUT_DIR all

## What the phone still needs for Witcher 3

1. The GOG offline installer on the phone (about 50 GB in parts). Extraction can run part by part and delete each part
   once passed, so the phone never holds all of it at once; not built yet.
2. A CR2W reader for meshes (.w2mesh and their buffers), textures (texture.cache) and the world (.w2w, terrain tiles).
3. Bake one area (White Orchard first) into regions, upload to Telegram, play it with the rules engine.
