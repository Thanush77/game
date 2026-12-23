"""STEP 4.2 Mac-side relay: Saved Messages -> HTTP -> HaloCubeNode stream mode.
Packs the six drive-step (0.5 m) AV1 face streams of one STEP 3 configuration into a position-interleaved segment
(wire format in HaloCubeNode/App/Stream.swift), uploads it once to Saved Messages, then serves GET /stream: every lap
is downloaded again from Telegram (pipelined 512-KiB GetFile requests, `--parallel` outstanding) and written to the
phone in order. The uploaded message is deleted in `finally` and verified gone. FloodWait is obeyed and recorded.
Usage: step4_relay.py <step3 tag without _<face>.mp4, e.g. textured_1977_av1_q30_p4_s5> [--parallel 16] [--cap-mb 300]"""
import argparse, asyncio, hashlib, io, json, os, plistlib, struct, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; GAME = HERE.parents[1]
FFMPEG = "/Users/syedkhaja/game/Reports/local/halo-tools/bin/ffmpeg"
FACES = ["px", "nx", "pz", "nz", "py", "ny"]; PIECE = 512 * 1024

def av1c(mp4: bytes) -> bytes:
    i = mp4.index(b"av1C"); size = struct.unpack(">I", mp4[i - 4:i])[0]; return mp4[i + 4:i - 4 + size]

def tus(path):
    ivf = subprocess.run([FFMPEG, "-loglevel", "error", "-i", path, "-c", "copy", "-f", "ivf", "-"], capture_output=True, check=True).stdout
    assert ivf[:4] == b"DKIF"; hl = struct.unpack("<H", ivf[6:8])[0]; w, h = struct.unpack("<HH", ivf[12:16]); o = hl; out = []
    while o < len(ivf):
        n = struct.unpack("<I", ivf[o:o + 4])[0]; out.append(ivf[o + 12:o + 12 + n]); o += 12 + n
    return w, h, out

def record(rtype, face, pos, payload):
    return struct.pack("<IBBBBII", 0x4F4C4148, rtype, face, 2, 0, pos, len(payload)) + payload

def pack(tag):
    parts, frames = [], []
    for fi, f in enumerate(FACES):
        p = GAME / f"halo_py/streams/step3/{tag}_{f}.mp4"; w, h, t = tus(str(p))
        parts.append(record(1, fi, 0, struct.pack("<HH", w, h) + av1c(p.read_bytes()))); frames.append(t)
    n = len(frames[0]); assert all(len(t) == n for t in frames)
    for pos in range(n):
        for fi in range(6): parts.append(record(2, fi, pos, frames[fi][pos]))
    return b"".join(parts), n

async def main(a):
    from telethon import TelegramClient, functions, types
    from telethon.errors import FloodWaitError
    env = dict(os.environ)
    if not (env.get("TG_API_ID") and env.get("TG_API_HASH")):
        with open("/Users/syedkhaja/game/Reports/local/TelegramConfig.plist", "rb") as h: v = plistlib.load(h)
        env["TG_API_ID"], env["TG_API_HASH"] = str(v["api_id"]), v["api_hash"]
    seg, positions = pack(a.tag); digest = hashlib.sha256(seg).hexdigest()
    os.chdir(GAME)
    client = TelegramClient("halo_dev", int(env["TG_API_ID"]), env["TG_API_HASH"], flood_sleep_threshold=0)
    env.clear()
    res = dict(tag=a.tag, segment_bytes=len(seg), positions_per_lap=positions, parallel=a.parallel, flood_waits=[], laps=[],
               cap_bytes=a.cap_mb * 1_000_000, created_messages=0)
    created = []; served = asyncio.Event(); downloaded = [0]
    async def rpc(fn, stage):
        while True:
            try: return await fn()
            except FloodWaitError as e:
                res["flood_waits"].append(dict(stage=stage, seconds=e.seconds)); await asyncio.sleep(e.seconds)
    await client.connect()
    try:
        if not await client.is_user_authorized(): raise RuntimeError("existing session not authorized; no login attempted")
        bio = io.BytesIO(seg); bio.name = f"halo_drive_{digest[:16]}.bin"
        t0 = time.perf_counter(); msg = await rpc(lambda: client.send_file("me", bio, force_document=True, caption=f"halo-drive {digest}"), "upload")
        created.append(msg.id); res["created_messages"] = 1; res["upload_s"] = time.perf_counter() - t0
        doc = msg.document; loc = types.InputDocumentFileLocation(doc.id, doc.access_hash, doc.file_reference, "")
        borrowed = doc.dc_id != client.session.dc_id
        offsets = list(range(0, len(seg), PIECE))
        async def piece(off):
            sender = await client._borrow_exported_sender(doc.dc_id) if borrowed else client._sender
            try:
                r = await rpc(lambda: client._call(sender, functions.upload.GetFileRequest(loc, off, PIECE)), "stream")
            finally:
                if borrowed: await client._return_exported_sender(sender)
            if not isinstance(r, types.upload.File) or len(r.bytes) != min(PIECE, len(seg) - off): raise RuntimeError("bad GetFile piece")
            downloaded[0] += len(r.bytes); return r.bytes
        async def handle(reader, writer):
            await reader.readuntil(b"\r\n\r\n")
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\nConnection: close\r\n\r\n")
            start = time.perf_counter(); res["client_connected_utc"] = time.time()
            gate = asyncio.Semaphore(a.parallel); queue = []
            def jobs():
                lap = 0
                while True:
                    for off in offsets: yield lap, off
                    lap += 1
            gen = jobs(); lap_t = {}
            async def fetch(lap, off):
                async with gate:
                    lap_t.setdefault(lap, time.perf_counter()); return lap, off, await piece(off)
            try:
                for _ in range(a.parallel + 2): queue.append(asyncio.create_task(fetch(*next(gen))))
                while downloaded[0] < res["cap_bytes"] and time.perf_counter() - start < a.seconds:
                    lap, off, data = await queue.pop(0)
                    queue.append(asyncio.create_task(fetch(*next(gen))))
                    writer.write(data); await writer.drain()
                    if off == offsets[-1]:
                        res["laps"].append(dict(lap=lap, t_done_s=time.perf_counter() - start, t_first_request_s=lap_t[lap] - start))
            except (ConnectionError, asyncio.IncompleteReadError) as e:
                res["client_disconnect"] = type(e).__name__
            finally:
                for t in queue: t.cancel()
                await asyncio.gather(*queue, return_exceptions=True)
                res["serve_seconds"] = time.perf_counter() - start; res["telegram_bytes_downloaded"] = downloaded[0]
                writer.close(); served.set()
        server = await asyncio.start_server(handle, a.host, a.port)
        print(f"relay ready http://{a.host}:{a.port}/stream segment {len(seg)} B, {positions} positions/lap", flush=True)
        try: await asyncio.wait_for(served.wait(), timeout=a.wait)
        except asyncio.TimeoutError: res["error"] = "no client connected"
        server.close()
    finally:
        if created:
            await rpc(lambda: client.delete_messages("me", created), "cleanup")
            left = await rpc(lambda: client.get_messages("me", ids=created), "verify")
            res["leftover_test_messages"] = sum(m is not None and not isinstance(m, types.MessageEmpty) for m in left)
        await client.disconnect()
        if res["laps"]:
            span = res["laps"][-1]["t_done_s"]; res["telegram_MBps_during_stream"] = res["telegram_bytes_downloaded"] / 1e6 / max(res.get("serve_seconds", span), 1e-9)
        (HERE / f"step4_relay_{a.tag}.json").write_text(json.dumps(res, indent=1))
        print(json.dumps({k: v for k, v in res.items() if k != "laps"}, indent=1), flush=True)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("--parallel", type=int, default=16)
    ap.add_argument("--cap-mb", type=int, default=300); ap.add_argument("--seconds", type=float, default=75)
    ap.add_argument("--host", default="0.0.0.0"); ap.add_argument("--port", type=int, default=8787); ap.add_argument("--wait", type=float, default=600)
    asyncio.run(main(ap.parse_args()))
