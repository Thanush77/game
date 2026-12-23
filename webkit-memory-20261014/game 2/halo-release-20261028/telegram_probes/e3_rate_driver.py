#!/usr/bin/env python3
"""E3 - the concurrency ceiling, measured from the client.

Runs on your Mac, not on Telegram. Fires N concurrent HTTPS calls at the
deployed E2 compute probe and measures (a) sustained invocations/sec and
(b) where throttling starts. This is standard load-testing of your OWN bot
endpoint, not an attack on anyone - keep the concurrency modest and stop once
you see the throttle, which is exactly the number you came for.

    python e3_rate_driver.py https://<your-bot>.t.me/compute?ms=300

Aggregate Telegram compute = per_core_gflops (E2) x cores (E2/E1)
                             x sustained_invocations_per_sec (this script).
"""
import sys, time, asyncio, statistics
try:
    import aiohttp
except ImportError:
    sys.exit("pip install aiohttp")

async def one(session, url):
    t0 = time.perf_counter()
    try:
        async with session.get(url, timeout=30) as r:
            await r.text(); return time.perf_counter() - t0, r.status
    except Exception as e:
        return time.perf_counter() - t0, repr(e)[:40]

async def burst(url, concurrency, total):
    conn = aiohttp.TCPConnector(limit=concurrency)
    async with aiohttp.ClientSession(connector=conn) as s:
        t0 = time.perf_counter(); done = []
        sem = asyncio.Semaphore(concurrency)
        async def guarded():
            async with sem: done.append(await one(s, url))
        await asyncio.gather(*[guarded() for _ in range(total)])
        wall = time.perf_counter() - t0
    oks = [d for d, st in done if st == 200]
    return {"concurrency": concurrency, "sent": total, "ok": len(oks),
            "wall_s": round(wall, 2), "invocations_per_sec": round(len(oks) / wall, 1),
            "latency_p50_ms": round(statistics.median(oks) * 1e3, 1) if oks else None}

async def main(url):
    print(f"probing {url}")
    for c in (1, 4, 16, 64, 256):              # stop climbing once ok-rate plateaus
        r = await burst(url, c, c * 8)
        print(r)
        if r["ok"] < r["sent"] * 0.9:
            print(f"-> throttle near concurrency {c}: sustained ~{r['invocations_per_sec']}/s")
            break

if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else sys.exit("need probe URL")))
