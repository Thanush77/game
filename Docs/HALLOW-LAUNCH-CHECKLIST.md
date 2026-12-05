# HALLOW real-game launch checklist

Updated 2026-10-20. Checked items have recorded evidence; unchecked items are
required work, not predictions. Target: HALLOW → Android/Winlator → the user's
Telegram-backed GTA V, with no Mac, USB or extra app required for play.

- [x] Native ARM64 interpretation and kernel capability checks on the iPhone.
- [x] Android framework boot in the software-graphics configuration.
- [x] Original Winlator APK and ARM64 libraries installed and independently sealed.
- [x] Native Metal rendering and a real guest GPU resource upload/readback.
- [x] Small headless kernel checkpoint survives replacement of the app process.
- [x] Private guest/app file exchange and real 1280×720 framebuffer decoding on
  the phone. The captured frames were black during boot, not Winlator or GTA.
- [x] Declare the VM's absent Wi-Fi/Bluetooth hardware through Android's normal
  feature configuration; detect Java system-server fatal exceptions correctly.
- [x] Correct Redroid/Linux cgroup initialization order. The real-kernel
  regression reproduces four EPERM failures and verifies four successful
  mounts plus CPU/cpuset task membership after the correction. Phone v34
  reaches Activity Manager with zero recorded controller mount failures.
- [x] Load the matched PF_KEY driver and dependency. Phone v36's real socket
  capability check passes; the later network-stat map-swap path still needs
  its own successful runtime observation.
- [ ] Stable Android boot with accelerated graphics and no system-server crash.
  v37 reached Activity Manager and screen-enable, with no recorded native or
  system-server fatal. Real QMP thermal pause/resume preserved the VM. It ended
  at its 900.627-second wall deadline, including 223.266 seconds in its first
  cooling pause and part of a second pause. No boot-completed property or
  Winlator process. The last captured 1280×720 image remains entirely black.
- [ ] Winlator activity starts, remains responsive and renders a real window.
- [ ] Android output reaches the iPhone display; controls reach its input queue.
- [ ] Winlator container and Windows graphics initialize correctly.
- [ ] Telegram-backed game access is connected to this backend, with explicit
  local cache/offline availability and real read/error semantics.
- [ ] Real GTA loading screen is presented in this backend.
- [ ] Real GTA gameplay, input and audio work in HALLOW.
- [ ] Fresh standalone launch is measured with USB disconnected and no Mac.
- [ ] Play → first genuine GTA loading screen is under 60 seconds.
- [ ] Sustained gameplay FPS, frame times, memory and thermal behavior are measured;
  60+ FPS is a target, not an established result.
- [ ] Background/resume, exit/relaunch and failure recovery are verified.

The headless checkpoint and accelerated GPU currently cannot be combined:
the pinned QEMU VirGL device explicitly blocks migration. Do not remove that
blocker or call an incomplete GPU restore successful. Fast startup requires
real lifecycle support or a separately validated architecture.

Current evidence: `Reports/local/android-system-20261019/` contains the v37
Android replay, `cgroup-runtime-integration-qualification.json`, graphics-v3
and checkpoint-v4 qualifications. The original system-server
services.odex already uses compiler-filter=speed; simply enabling AOT again
is not a new optimization. The separate SPICE/Metal frontend is compiled and
signed but was not installed or qualified for Redroid display output.
HALLOW's existing
UI, loading screen, Telegram manifests and game bytes remain unchanged.
