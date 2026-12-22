#!/usr/bin/env python3
"""SALTLINE and Telegram, from the Mac (no phone): is the Mac's own Telegram session signed in?

Run by run_saltline.sh when the lane file TG_CHECK exists, with the Python of the October test folder (it has Telethon).
Uses a copy of that folder's session file, so the original is never written. It only connects and asks whether the session
is signed in: nothing is sent, read or listed. No name, phone number or key is printed or stored.
Result: Reports/local/saltline-lane/tg-status.json  {"signedIn": true|false, "error": "..."}
"""
import asyncio, json, plistlib, shutil, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OLD = ROOT / 'Reports/local/webkit-memory-20261014/game 2/halo_dev.session'
OWN = ROOT / 'Reports/local/saltline-telegram'; OUT = ROOT / 'Reports/local/saltline-lane/tg-status.json'


async def main():
    st = {'checkedUTC': datetime.now(timezone.utc).isoformat(), 'signedIn': False}
    try:
        from telethon import TelegramClient
        OWN.mkdir(parents=True, exist_ok=True); OWN.chmod(0o700)
        mine = OWN / 'saltline.session'
        if not mine.exists():
            if not OLD.exists(): raise FileNotFoundError('no Telegram session on this Mac')
            shutil.copy2(OLD, mine); mine.chmod(0o600)
        cfg = plistlib.load(open(ROOT / 'Reports/local/TelegramConfig.plist', 'rb'))
        c = TelegramClient(str(mine), int(cfg['api_id']), cfg['api_hash'])
        await asyncio.wait_for(c.connect(), 40)
        st['signedIn'] = bool(await asyncio.wait_for(c.is_user_authorized(), 40))
        await c.disconnect()
    except Exception as e:
        st['error'] = type(e).__name__ + ': ' + str(e)[:160]
    OUT.write_text(json.dumps(st, indent=1) + '\n'); print('telegram signed in:', st['signedIn'], st.get('error', ''))


asyncio.run(main())
