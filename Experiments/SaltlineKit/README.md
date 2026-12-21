# SaltlineKit: SALTLINE "Car Game" inside Hallow (HALLOW GTA Test, `local.HaloCubeNode`)

21 Dec 2026. The installed HALLOW GTA Test is a re-signed copy of a 9 Nov build, and `PCGameRuntime.xcodeproj` can't be
rebuilt on this Mac: the whole `ThirdParty/` folder (TDLib, LLVM 15, Unicorn, FreeType, Wine pieces; 102 paths) is gone.
So the Car Game ships as a separate framework added to that exact app, without changing the app's own code.

- `Sources/`: the SALTLINE screen (`SaltlineScreen.swift`), the Car Game web view (`CarGameView.swift`, from the handoff),
  SALTLINE's own Telegram client (`SaltlineTelegram.swift`, TDLib 1.8.71 linked in privately), the zip extractor
  (`SaltlineUnzip.swift`: stored/deflate, ZIP64, CRC-checked, Windows paths) and the on-screen launcher button.
- Telegram: its own database in `Application Support/SALTLINE-Telegram`, so HALLOW's Telegram session is never opened.
  The user signs in once inside SALTLINE (phone, code, password typed by him). It finds `SALTLINE-car-game.zip` in Saved
  Messages, downloads it, unzips into `Application Support/SALTLINE/`, then frees its downloaded copy.
- `build.sh` builds `build/SaltlineKit.framework` with swiftc (TDLibFramework from JSNOWCells' package cache).
- `add_to_hallow.py SOURCE.app OUT_DIR PROFILE IDENTITY NAME` copies the app, adds one *weak* load command, adds the
  framework, sets the display name, and signs with the app's existing entitlements (keychain group `5D24ZUVL72.*`).

Re-sign after the profile expires (free team: 7 days; current one ends 28 Dec 2026). Run any
`xcodebuild -project PCGameRuntime.xcodeproj -scheme PCGameRuntime -destination id=<iPhone> -allowProvisioningUpdates build`
(it fails on ThirdParty but renews the `local.HaloCubeNode` profile first), then rerun `add_to_hallow.py` on
`Reports/local/saltline-car-game-20261221/resigned-v1/HALLOW.app` and `xcrun devicectl device install app`.
