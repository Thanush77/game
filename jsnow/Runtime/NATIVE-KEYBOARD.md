# Native keyboard path

The native HALLOW screen now has held virtual-key controls connected to the
native jsnow session, rather than the unrelated legacy Wine host input slot.
The keys are W/A/S/D, Space, Left Shift, E, F, Enter and Escape. Touch-up,
drag-out, cancellation and view removal release the corresponding key. Pausing,
backgrounding, cancellation and normal worker completion clear session state.

`NativeSessionControl.c` owns a bounded, mutex-protected 256-key state per
session. Press edges latch until that key is queried; repeated down publication
does not create a new edge. Generic Shift/Control/Alt reflect their left/right
aggregate. Separate sessions have separate state; the active native callback
is scoped to the exclusive engine thread and cleared on return. The Swift
session owns the state until the detached worker releases its control token.

`PCJitFreeProcessConfig.keyboard` is a copied optional provider capability with
caller-owned lifetime, inherited by the existing child configuration path.
The production USER syscall handler for the pinned `NtUserGetAsyncKeyState`
(0x13d0) validates the signed 32-bit virtual-key argument and exposes only the
0x8000 held bit and 0x0001 recent-press bit. No guest pointer enters native input.
Null providers retain the old unsupported-input behaviour. This read route is
available before a process registers a window class.

This follows Microsoft's [GetAsyncKeyState contract](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getasynckeystate).
It deliberately does not substitute asynchronous state for
[GetKeyboardState](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getkeyboardstate),
whose state advances as each thread removes input messages from its queue.

**Coverage limit:** native queued keyboard messages, character translation,
relative mouse/raw input, camera controls and XInput are not implemented by
this change. The previous Arena user confirmation belongs to a different
runtime. These sources do not establish that GTA accepts native touch input,
that the game reaches playable gameplay, or any FPS/resource/heat target.

Focused verification from repository root:

```sh
python3 Scripts/verify_jsnow_native_keyboard.py \
  --output Reports/local/jsnow-20261029/native-keyboard-fresh
```

The verifier checks the real C state, exclusive session callback and production
USER handler under ASan/UBSan, including concurrent UI publication/query/reset,
short taps, modifier aggregation, invalid keys, reserved-bit masking, null
providers and cleanup. It compiles the actual control, bridge and startup probe
for arm64 iOS18. It makes no device/app/Telegram/game operation.
`Reports/local/jsnow-20261029/native-keyboard-v1/receipt.json` records the
precise sources at verification time; a later UIKit property-name correction
is covered by the isolated unsigned application build instead.
