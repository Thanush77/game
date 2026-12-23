#!/usr/bin/env python3
"""Run the Halo render host: capture a real game and stream it to the phone.

  python host_run.py --source screen --res 1280x720 --fps 60 --codec hevc_videotoolbox
  python host_run.py --source scene  --res 1280x720            # no game needed

Then launch the iOS client pointed at this machine's LAN IP and port 9001.
"""
import argparse, time, socket, sys
sys.path.insert(0, ".")
from halo_stream import transport
from halo_stream.server import StreamServer
from halo_stream.capture import SceneSource, ScreenCapture
from halo_stream.profiles import PROFILES, pick_encoder, decoder_for


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80)); return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["screen", "scene"], default="scene")
    ap.add_argument("--profile", choices=sorted(PROFILES), default=None,
                    help="120 fps preset, e.g. 1080p120 or iphone16pro")
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--fps", type=int, default=120)
    ap.add_argument("--bitrate", type=float, default=25.0, help="Mbit/s")
    ap.add_argument("--codec", default=None,
                    help="default: fastest hardware encoder available")
    ap.add_argument("--port", type=int, default=9001)
    ap.add_argument("--seconds", type=float, default=0, help="0 = run until Ctrl-C")
    a = ap.parse_args()
    if a.profile:
        w, h, a.fps, br, kind = PROFILES[a.profile]
        a.bitrate = br / 1e6
    else:
        w, h = (int(x) for x in a.res.split("x"))
        kind = "hevc"
    if a.codec is None:
        a.codec = pick_encoder(kind)
        if a.codec.startswith("lib"):
            print(f"WARNING: no hardware encoder found; {a.codec} cannot hold a "
                  f"{1000/a.fps:.2f} ms frame budget at this resolution.", flush=True)

    src = (ScreenCapture(w, h, a.fps) if a.source == "screen"
           else SceneSource(w, h))

    print(f"Halo host on {lan_ip()}:{a.port}  {w}x{h}@{a.fps} {a.codec} "
          f"{a.bitrate} Mbit/s\nWaiting for the phone to connect...", flush=True)
    ep, addr = transport.udp_listen(("0.0.0.0", a.port))
    print(f"client connected from {addr[0]}:{addr[1]}", flush=True)

    sv = StreamServer(ep, fps=a.fps, bitrate=int(a.bitrate * 1e6), codec=a.codec)
    sv.start_encoder(w, h)

    period = 1.0 / a.fps
    start = time.monotonic()
    i = 0
    try:
        while a.seconds == 0 or time.monotonic() - start < a.seconds:
            target = start + i * period
            while True:
                dt = target - time.monotonic()
                if dt <= 0:
                    break
                sv.pump_input()
                time.sleep(min(dt, 0.0005))
            sv.pump_input()
            frame = src.read()
            if frame is None:
                break
            sv.send_frame(frame, time.monotonic_ns())
            i += 1
            if i % (a.fps * 5) == 0:
                import numpy as np
                print(f"{i} frames | encode p50 {np.percentile(sv.encode_ms,50):.1f} ms"
                      f" | mean {np.mean(sv.frame_bytes)/1024:.0f} kB/frame"
                      f" | input pkts {sv.input_seen}", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        sv.ep.send(b"")
        print(f"stopped after {i} frames", flush=True)


if __name__ == "__main__":
    main()
