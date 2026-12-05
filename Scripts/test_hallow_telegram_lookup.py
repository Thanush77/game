#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure finite arithmetic via one temporary file in OWN Saved Messages.

Default: offline exhaustive controls only. --live-telegram uploads one 256KiB
truth table, verifies it, measures uncached partial reads, then removes only
that exact verified test message. No bot, external recipient, game read, login,
phone operation or persisted authorization. Stop on flood waits; no evasion.
"""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path
import random
import sqlite3
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'CloudGaming/telegramLookup'))
from arithmetic import PAGE_BYTES, TABLE_BYTES, add_u32, address, complete_table_storage, decode, make_table


def require(condition, description):
    if not condition:
        raise ValueError(description)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, data, *, private=False):
    raw = (json.dumps(data, indent=2) + '\n').encode()
    if private:
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as stream:
            stream.write(raw)
    else:
        temporary = path.with_suffix('.tmp')
        temporary.write_bytes(raw)
        temporary.replace(path)


def timing(values):
    require(bool(values), 'no measurements')
    ordered = sorted(values)
    return {'samples': len(values), 'minMS': ordered[0],
            'medianMS': (ordered[(len(values)-1)//2] + ordered[len(values)//2])/2,
            'p95MS': ordered[math.ceil(0.95*len(values))-1], 'maxMS': ordered[-1]}


def bit_reference(a, b, carry):
    # Independent bitwise full-adder reference, not the table generator's +.
    result = 0
    for bit in range(8):
        x, y = (a >> bit) & 1, (b >> bit) & 1
        result |= (x ^ y ^ carry) << bit
        carry = (x & y) | (carry & (x ^ y))
    return result, carry


async def local_controls(table):
    checked = 0
    for a in range(256):
        for b in range(256):
            for carry in range(2):
                offset, slot = address(a, b, carry)
                observed = tuple(table[offset + slot:offset + slot + 2])
                require(observed == bit_reference(a, b, carry), 'table oracle mismatch')
                checked += 1
    cases = [(0, 0), (0xFFFFFFFF, 1), (0xFFFFFFFF, 0xFFFFFFFF),
             (0x7FFFFFFF, 1), (0x00FFFFFF, 1), (0x10203040, 0xFFEEDDCC)]
    rng = random.Random(0x48414C4F)
    cases += [(rng.getrandbits(32), rng.getrandbits(32)) for _ in range(128)]
    runtime_checks = 0
    for prefetch in (False, True):
        for a, b in cases:
            calls = []
            async def fetch(offset):
                calls.append(offset)
                return table[offset:offset + PAGE_BYTES]
            result = await add_u32(a, b, fetch, prefetch=prefetch)
            require(result == ((a+b) & 0xFFFFFFFF, (a+b) >> 32), '32-bit oracle mismatch')
            expected = len({address((a >> shift) & 255, 0, 0)[0]
                            for shift in range(0, 32, 8)}) if prefetch else 4
            require(len(calls) == expected and all(x % PAGE_BYTES == 0 for x in calls),
                    'runtime read count/alignment mismatch')
            runtime_checks += 1
    invalid = 0
    for args in [(-1,0,0), (256,0,0), (0,256,0), (0,0,2), (True,0,0)]:
        try: address(*args)
        except ValueError: invalid += 1
        else: raise ValueError('invalid table input accepted')
    for raw, slot in [(b'',0), (bytes(PAGE_BYTES-1),0), (bytes(PAGE_BYTES),-2),
                      (bytes(PAGE_BYTES),1), (bytes(PAGE_BYTES),PAGE_BYTES)]:
        try: decode(raw,slot)
        except ValueError: invalid += 1
        else: raise ValueError('invalid table response accepted')
    corrupted = bytearray(table[:PAGE_BYTES]); corrupted[0] ^= 1
    require(decode(bytes(corrupted),0) != bit_reference(0,0,0),
            'corruption negative control did not detect wrong arithmetic')
    return {'status': 'PASS_LOCAL_TABLE_CONTROLS', 'exhaustiveByteCases': checked,
            'u32CasesBothModes': runtime_checks, 'invalidInputsRejected': invalid,
            'validLookingCorruptionDetectedByOracle': True,
            'tableBytes': len(table), 'tableSHA256': hashlib.sha256(table).hexdigest(),
            'tableGenerationHost': 'development Mac', 'telegramExecutionProved': False}


async def live(args, table, report):
    from publish_hallow_saved_catalog import configuration
    from telethon import TelegramClient, functions
    from telethon.crypto import AuthKey
    from telethon.sessions import MemorySession

    inventory = json.loads(args.original_inventory.read_bytes())
    owner = inventory['chat']
    require(type(owner) is int and owner > 0, 'invalid bound account')
    protected = {part['message'] for entry in inventory['files'] for part in entry['parts']}
    api_id, api_hash = configuration(args.api_config)
    with sqlite3.connect(args.session.resolve().as_uri()+'?mode=ro', uri=True) as database:
        row = database.execute('SELECT dc_id,server_address,port,auth_key FROM sessions').fetchone()
    require(row is not None and row[3], 'existing authorization required')
    session = MemorySession(); session.set_dc(row[0],row[1],row[2]); session.auth_key=AuthKey(data=row[3])
    client = TelegramClient(session, api_id, api_hash, flood_sleep_threshold=0,
                            request_retries=0, connection_retries=1, timeout=15)
    def forbidden(*unused, **kwargs):
        raise ValueError('operation outside own-file arithmetic experiment')
    for name in ['start','sign_in','log_out','send_message','forward_messages','edit_message']:
        setattr(client,name,forbidden)

    run_id = uuid.uuid4().hex
    caption = 'HALLOW-ARITHMETIC-EXPERIMENT '+run_id+'; temporary finite lookup table'
    filename = 'hallow-add8-carry-'+run_id+'.bin'
    message = None
    cleanup_allowed = False
    phase = 'verification'
    rpc_rows = []
    original_call = client._call
    async def observed_call(sender, request, *call_args, **kwargs):
        if isinstance(request,functions.upload.GetFileRequest):
            require(len(rpc_rows) < 96, 'bounded file-request budget exceeded')
            if phase in ('serial','prefetch','dependency'):
                require(request.limit == PAGE_BYTES and request.offset % PAGE_BYTES == 0
                        and 0 <= request.offset < TABLE_BYTES, 'unexpected live arithmetic read')
            row = {'phase':phase, 'offset':request.offset, 'requestedBytes':request.limit,
                   'status':'INCOMPLETE'}
            rpc_rows.append(row)
            begin = time.perf_counter_ns()
            result = await original_call(sender,request,*call_args,**kwargs)
            row.update(milliseconds=(time.perf_counter_ns()-begin)/1e6,
                       receivedBytes=len(result.bytes),status='RETURNED')
            return result
        return await original_call(sender,request,*call_args,**kwargs)
    client._call = observed_call

    def owned(msg):
        return bool(msg and msg.chat_id == owner and msg.sender_id == owner and msg.out
                    and msg.fwd_from is None and msg.message == caption and msg.document
                    and msg.document.size == TABLE_BYTES and msg.file.name == filename
                    and msg.id*(1<<20) not in protected)

    report.update(liveAttempted=True, temporaryMessagesSent=0, temporaryMessagesRemoved=0,
                  gamePayloadBytesRead=0, gameMessagesModified=0, recipients='own Saved Messages only')
    try:
        await client.connect()
        require(await client.is_user_authorized(), 'existing authorization unavailable; no login attempted')
        me = await client.get_me()
        require(me and me.id == owner and not me.bot, 'bound account differs')
        payload = io.BytesIO(table); payload.name = filename
        message = await client.send_file('me',payload,caption=caption,force_document=True)
        report['temporaryMessagesSent'] = 1
        save(args.output/'private-binding.json',
             {'owner':owner,'message':message.id,'caption':caption,'filename':filename,
              'tableSHA256':hashlib.sha256(table).hexdigest()},private=True)
        require(owned(message), 'created test document differs from exact binding')
        raw = await client.download_media(message,file=bytes)
        require(raw == table, 'uploaded table failed full independent byte readback')
        cleanup_allowed = True
        del raw
        async def fetch(offset):
            iterator = client.iter_download(message.document,offset=offset,limit=1,
                        chunk_size=PAGE_BYTES,request_size=PAGE_BYTES,file_size=TABLE_BYTES)
            try: raw = bytes(await iterator.__anext__())
            finally: await iterator.close()
            require(len(raw) == PAGE_BYTES, 'partial-file page is short')
            return raw

        # Establish the file connection first; warmup is recorded separately.
        phase = 'warmup'
        require(await fetch(0) == table[:PAGE_BYTES], 'warmup page differs')
        vectors = [(0,0), (0xFFFFFFFF,1), (0xFFFFFFFF,0xFFFFFFFF),
                   (0x7FFFFFFF,1), (0x00FFFFFF,1), (0x10203040,0xFFEEDDCC),
                   (0x89ABCDEF,0x76543210), (0x7F80FE01,0x808001FF)]
        rows = []
        # Alternate mode order to avoid assigning every warm result to one mode.
        for index,(a,b) in enumerate(vectors):
            for prefetch in ((False,True) if index % 2 == 0 else (True,False)):
                phase = 'prefetch' if prefetch else 'serial'
                before = len(rpc_rows)
                begin = time.perf_counter_ns()
                result = await add_u32(a,b,fetch,prefetch=prefetch)
                elapsed = (time.perf_counter_ns()-begin)/1e6
                require(result == ((a+b)&0xFFFFFFFF,(a+b)>>32), 'live arithmetic differs')
                expected_calls = len({address((a>>shift)&255,0,0)[0]
                                      for shift in range(0,32,8)}) if prefetch else 4
                require(len(rpc_rows)-before == expected_calls, 'not one actual RPC per required page')
                rows.append({'mode':phase,'a':a,'b':b,'result':result[0], 'carry':result[1],
                             'milliseconds':elapsed,'actualFileRPCs':len(rpc_rows)-before})
                save(args.output/'live-samples.json',{'arithmetic':rows,'fileRPCs':rpc_rows})
                await asyncio.sleep(0.3)
        # Output becomes the next input: batches within a step cannot remove
        # these four state-dependent barriers. This is still only a tiny kernel.
        phase = 'dependency'
        state = expected = 0x17395B7D
        dependency_rows = []
        for increment in [0xC9E30721,0x30527496,0x89ABCDEF,0x10293847]:
            begin = time.perf_counter_ns(); before = len(rpc_rows)
            state, carry = await add_u32(state,increment,fetch,prefetch=True)
            elapsed = (time.perf_counter_ns()-begin)/1e6
            expected = (expected+increment)&0xFFFFFFFF
            require(state == expected, 'dependent arithmetic differs')
            dependency_rows.append({'increment':increment,'result':state,'milliseconds':elapsed,
                                    'actualFileRPCs':len(rpc_rows)-before})
        save(args.output/'live-samples.json',{'arithmetic':rows,'dependent':dependency_rows,
                                             'fileRPCs':rpc_rows})
        report.update(liveStatus='PASS_LIVE_FINITE_LOOKUP_ONLY',
            serial=timing([r['milliseconds'] for r in rows if r['mode']=='serial']),
            prefetched=timing([r['milliseconds'] for r in rows if r['mode']=='prefetch']),
            dependentStep=timing([r['milliseconds'] for r in dependency_rows]),
            dependentFourStepMS=sum(r['milliseconds'] for r in dependency_rows),
            correctLiveU32Results=len(rows)+len(dependency_rows),
            actualArithmeticFileRPCs=sum(r['phase'] in ('serial','prefetch','dependency') for r in rpc_rows),
            arithmeticResponseBytes=sum(r['receivedBytes'] for r in rpc_rows
                                        if r['phase'] in ('serial','prefetch','dependency')),
            fileServerPerformed='returned precomputed bytes at requested offsets',
            clientPerformed=['page addressing','carry selection','result assembly','RPC orchestration'],
            offlinePrecomputation='development Mac')
    finally:
        try:
            if cleanup_allowed:
                current = await client.get_messages('me',ids=message.id)
                require(owned(current) and current.document.id == message.document.id,
                        'exact test binding changed; cleanup refused')
                await client.delete_messages('me',[message.id],revoke=True)
                remaining = await client.get_messages('me',ids=message.id)
                require(remaining is None, 'exact test cleanup not confirmed')
                report.update(temporaryMessagesRemoved=1,temporaryMessagesRemaining=0)
            elif message is not None:
                report['temporaryMessageMayRemain'] = True
        finally:
            save(args.output/'file-rpcs.json',rpc_rows)
            await client.disconnect()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--live-telegram',action='store_true')
    parser.add_argument('--session',type=Path)
    parser.add_argument('--api-config',type=Path)
    parser.add_argument('--original-inventory',type=Path)
    args=parser.parse_args()
    if args.live_telegram and not all([args.session,args.api_config,args.original_inventory]):
        parser.error('live mode requires existing session, API configuration and original inventory')
    args.output.mkdir(parents=True,exist_ok=False)
    source_paths=[Path(__file__),ROOT/'CloudGaming/telegramLookup/arithmetic.py']
    protected=[p for p in [args.session,args.api_config,args.original_inventory] if p is not None]
    before={str(p.resolve()):digest(p) for p in source_paths+protected}
    report={'schema':'hallow.telegram-file-arithmetic/1','status':'INCOMPLETE',
            'startedUTC':datetime.now(timezone.utc).isoformat(),'liveAttempted':False,
            'gameExecuted':False,'arbitraryCPUOrGPUExecutionOnTelegram':False,
            'phoneBudgetMeasured':False,'game120FPSMeasured':False,
            'inputAndSourceSHA256':before,
            'completeTwoU32InputFourByteOutputTableBytes':complete_table_storage(64,4),
            'frameIntervalAt120FPSMS':1000/120}
    try:
        table=make_table()
        report['local']=asyncio.run(local_controls(table))
        save(args.output/'receipt.json',report)
        if args.live_telegram:
            asyncio.run(live(args,table,report))
            require(report.get('temporaryMessagesRemaining') == 0,'temporary message cleanup unconfirmed')
        require(all(digest(Path(name)) == value for name,value in before.items()),
                'original input/source bytes changed')
        report.update(status='PASS_FINITE_TABLE_EXPERIMENT_ONLY',originalInputsUnchanged=True)
    except Exception as error:
        # Exception text can include transport details; keep keys/account data out.
        report.update(status='INCOMPLETE',errorType=type(error).__name__)
        if hasattr(error,'seconds'): report['retryAfterSeconds']=error.seconds
    finally:
        report['completedUTC']=datetime.now(timezone.utc).isoformat()
        save(args.output/'receipt.json',report)
    print(json.dumps({k:v for k,v in report.items() if k!='inputAndSourceSHA256'},indent=2))
    raise SystemExit(0 if report['status']=='PASS_FINITE_TABLE_EXPERIMENT_ONLY' else 1)


if __name__=='__main__':
    main()
