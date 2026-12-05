#!/usr/bin/env python3
"""Download the game already stored in Telegram onto the GPU host.

The game lives in your Telegram chat as chunked files. This pulls them down and
reassembles them on the machine that will actually run the game.

    pip install telethon
    export TG_API_ID=...  TG_API_HASH=...     # from my.telegram.org
    python fetch_game_from_telegram.py --chat "Saved Messages" --out D:/Games/GTAV

Credentials: never hardcode them. Read them from the environment, or from a
chmod-600 file you source. If the pair in the old session export was ever
shared, reissue it at my.telegram.org first.
"""
import os, sys, argparse, hashlib, asyncio

try:
    from telethon import TelegramClient
except ImportError:
    sys.exit("pip install telethon")


async def run(chat, out_dir, limit, verify):
    api_id = os.environ.get("TG_API_ID")
    api_hash = os.environ.get("TG_API_HASH")
    if not api_id or not api_hash:
        sys.exit("set TG_API_ID and TG_API_HASH in the environment")
    os.makedirs(out_dir, exist_ok=True)

    async with TelegramClient("halo_fetch", int(api_id), api_hash) as client:
        entity = await client.get_entity(chat)
        got = 0
        async for msg in client.iter_messages(entity, limit=limit):
            if not msg.file:
                continue
            name = msg.file.name or f"chunk_{msg.id}"
            dest = os.path.join(out_dir, name)
            if os.path.exists(dest) and os.path.getsize(dest) == msg.file.size:
                print(f"skip  {name} (already complete)")
                got += 1
                continue
            print(f"fetch {name}  {msg.file.size/1e6:.1f} MB", flush=True)
            await client.download_media(msg, dest)
            if verify:
                h = hashlib.sha256()
                with open(dest, "rb") as f:
                    for b in iter(lambda: f.read(1 << 20), b""):
                        h.update(b)
                print(f"      sha256 {h.hexdigest()[:16]}")
            got += 1
        print(f"\ndone: {got} files in {out_dir}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--chat", default="Saved Messages")
    ap.add_argument("--out", required=True, help="install directory on the GPU host")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--verify", action="store_true", help="print sha256 of each file")
    a = ap.parse_args()
    asyncio.run(run(a.chat, a.out, a.limit, a.verify))
