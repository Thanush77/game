# wrap, 25 December 2026: Telegram, HALLOW, signing, a fresh Mac

Branch `swift-try/wrap25`, start ddab731e, last commit 06bc1977. It merges into saltline-bake and the other four helpers' branches without conflict (tried at 07:20 IST).
NOTHING here has run on the phone or on Andrew's Mac, and nothing has been sent to or fetched from Telegram.

## Commits
f1e3305e store in Telegram | baf62aa3 card in HALLOW | bb2146bc signing, lane | 3504cd23 restore_mac.sh, fresh-Mac check, keys kept out of git | a843a201 fixes | 39f6190 screen pictures | 31cd5928 list pinned to commits | 06bc1977 screen words

## 1. The game's files in Telegram
What was there: Telegram.swift could send and fetch single files and packs of the old level's regions (one try each, no list of all files); PCGameRuntime's reader is for the other games. The pictures (playback, -ring, -car) had no way to Telegram at all.
Written: Sources/Store.swift (list, 64 MB packs, send, fetch, check), StoreScreen.swift (screen, sign-in fields, where the game takes its files from), Telegram.swift (reads the packs out of Saved Messages), saltline_store.py, store/saltline047c416.json.gz (10,394 files, 5.36 GB, each with sha256: small 150 MB, car 295, playback 1,333, ring 3,587).
All files are fetched before the drive, not while driving.
Measured (cloud Mac, 26 MB made-up level, a folder in Telegram's place): all 24 checks pass: broken off and gone on, damaged packs, files there already, a later version. Swift OK, 21 shaders OK. The screens were looked at in the simulator.
Only written: everything that really speaks to Telegram.
Flags: -no-store (as before), -store, -store-send, -store-fetch. Lane file NO_STORE.

## 2. SALTLINE from HALLOW
A title card in HALLOW's library (SaltlineKit/Sources-card) opens the SALTLINE app; PAUSE, LIBRARY opens HALLOW again. They stay TWO apps: HALLOW cannot be built from source (ThirdParty is gone), and SALTLINE needs 2 to 3 GB of memory. Compiled and linked in the cloud ("CARD OK"); never seen on a phone.
On the Mac: SaltlineKit/build.sh, then add_to_hallow.py on HALLOW.app, then install.

## 3. Signing (ends 28 December, 09:42 IST)
renew_signing.sh and signing.py; run_saltline.sh now takes the profile that lasts longest. The script lays the old profile aside so that Xcode asks for a new one; one Apple forum answer says Xcode makes a new one only after the old one has ended, so before the 28th it may give nothing. It then puts the old one back and says so. Not run on a Mac with an account.

## 4. A fresh clone
restore_mac.sh save | (nothing) | check. Proved on a cloud Mac from a fresh clone (780 MB): 5.36 GB back in 6 minutes, all 10,394 files right by sha256, two spoilt files repaired, run_saltline.sh compile: COMPILED OK (whole app, linked, not signed).
libjsnowbridge.a is in git. A clone lacks: TelegramConfig.plist, HALLOW.app (only copy: Reports/local/saltline-car-game-20261221/resigned-v1), the certificate and profile (they live in the Mac's keychain and ~/Library, not in the folder), films and old reports.

## What would prove it on the phone
1. Settings, Files, TELEGRAM: sign in, SEND; then `-store-send` status in Documents/store-status.json.
2. REMOVE FROM IPHONE, close, open: the store's screen, FETCH, PLAY; then the usual film and fps.
3. HALLOW, card, START, PAUSE, LIBRARY, and one other HALLOW game.

## Left
- After any push to saltline-car-files-20261225 or a pack branch: `saltline_store.py cloud store/saltline047c416.json.gz` (seconds) and commit.
- The list counts packs 2412264 and 2412265, which are not on the Mac or phone yet.
