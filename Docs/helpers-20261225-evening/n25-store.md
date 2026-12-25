# n25-store, 25 December 2026: SALTLINE into Andrew's own Telegram, sent by the Mac

Branch helper/n25-store. Nothing here has spoken to Telegram: everything was tried with a stand-in for Telethon (check/standin), written from Telethon's and Telegram's public pages, not from the version on the Mac.

## On the Mac
Lane file `Reports/local/saltline-lane/TG_SEND`, then any REQUEST word. First line: `send` (default), `check` or `plan`, then `--minutes N`, `--fetch N|all`, `--list FILE`; the word `beside` runs it in the background and leaves the lane free (lines in tg-send.log).
Order for tonight: 1. `plan` (Telegram not touched: are the files the list's?) 2. `beside send --minutes 480` 3. `check --fetch 3`.
- State: tg-send.json (packsThere, bytesThere, MBps, minutesLeft, error). TG_STOP stops it. TG_SEND.part = not all there yet: rename to TG_SEND, it goes on. TG_SEND.done = all there and checked.
- Ends with 0 done, 3 stopped, 4 missing or damaged at Telegram, 5 files are not the list's, 6 not signed in, 7 line or Telegram gave up, 8 another one runs.
- By the list in git: 106 packs, 6,972,593,972 bytes, 13,920 files, then a list of 1.5 MB.
- If `plan` ends with 5 because newer files are on the Mac: `saltline_store.py list STREAM x.json`, then `--list x.json` (full path, no spaces).
- Do not let a build fetch new pictures (PLAYBACK_KM, LOOK360_KM changed) while it sends: it notices, stops with 5 and leaves that pack out.
- The lid must stay open and the Mac on power (caffeinate does not hold a closed Mac awake).

## On the phone (Store.swift, StoreScreen.swift, Telegram.swift, App.swift)
- `-store-telegram`: the Mac's copy on the phone counts for nothing but stays; FETCH brings every pack; the game runs on those files alone. drive-status.json, `filesFrom`: "fetched from Telegram" or "copied from the Mac".
- The caption is read in one place (SLMessage), which the test uses too. Newest list decides whether a list must be sent. Leftover packs of a killed run are cleared. An unanswered search ends after 10 minutes, not 30.
- run_saltline.sh play, with -store-fetch in EXTRA_ARGS, watches store-status.json until the end. TelegramConfig.plist is taken from Reports/local if the old Data folder has none.

## With 7 GB
Memory: 1 MB at a time; nothing grows with the game. Disk: 7.0 GB + up to about 0.4 GB for three packs under way; the app asks for 7.6 GB free, and with -store-telegram the Mac's copy lies there as well (14 GB in all).
Files are fetched WHOLE before the drive; nothing is streamed while driving. The app must stay open and in front: iOS halts it in the background (it goes on from there later).

## The Swift error in 2a59767
It was real: `ask` had got a first parameter without a name, so the two calls `ask({ ... })` no longer fitted. The next commit (a2789ef6, `ask(within:)`) put it right, and that is the version that was merged; so the Mac built it.

## Tested (cloud Mac, commit 5753314, same files as a2789ef6; made-up level of 26 MB)
SWIFT OK, 22 shaders, STORE TEST OK (the phone's Store.swift takes all 27 packs the Python wrote, every file the same; the phone sending the same game sends nothing). Sender: all passed but one line, a mistake of the test (it counted the list under the wrong level's name); put right in 313024a1, that line not run again on a Mac.
Never tried: the phone's app with Telegram itself, `-store-telegram`, the watching in run_saltline.sh play.

## To play from Telegram on the phone, in this order
1. On the Mac: `TG_SEND` with `check --fetch 3` ends with 0.
2. A build with these sources and TelegramConfig.plist in its Data folder.
3. Andrew himself: Settings, Files, TELEGRAM: phone number, code, password.
4. EXTRA_ARGS: the usual line (it must have `-playback`) plus `-store -store-telegram -store-fetch`; REQUEST `play` (not `auto`). Phone on Wi-Fi and charger, app in front.
5. EXTRA_ARGS: the usual line plus `-store-telegram` alone (and the film flags); REQUEST `auto`. drive-status.json must say `filesFrom`: "fetched from Telegram".
6. Then without any of these flags: Settings, Files, REMOVE FROM IPHONE (it removes both copies, after asking Telegram for every pack), close, open: FETCH, PLAY.
