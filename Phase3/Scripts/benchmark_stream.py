#!/usr/bin/env python3
"""Measure the actual Swift pacer and pixel witness over a bounded real TLS stream.
Mac loopback evidence only. No account credentials, cloud provisioning or gameplay claims.
"""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import secrets
import ssl
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'CloudGaming/nativeArena'))
from tls_server import ArenaServer, create_identity, receive

async def run(args, mode, fault=False):
    folder = args.directory/mode
    folder.mkdir(parents=True, exist_ok=True)
    cert, key, _ = create_identity(folder, '127.0.0.1')
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert, key)
    token = secrets.token_hex(32)
    service = ArenaServer(args.producer.resolve(), folder, token, width=1280, fps=60, duration=args.duration)
    server = await asyncio.start_server(service.connection, '127.0.0.1', 0, ssl=context, limit=3_000_004)
    port = server.sockets[0].getsockname()[1]
    verified = ssl.create_default_context(cafile=str(cert))
    reader, writer = await asyncio.open_connection('127.0.0.1', port, ssl=verified, limit=3_000_004)
    hello = json.dumps({'kind':'hello','token':token}).encode()
    writer.write(struct.pack('>I',len(hello))+hello); await writer.drain()
    log = (folder/'probe-stderr.log').open('wb')
    process = await asyncio.create_subprocess_exec(str(args.probe.resolve()), mode, str(folder/'probe.json'),
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=log, limit=3_000_004)
    async def controls():
        while True:
            packet, _ = await receive(process.stdout, maximum=4096)
            writer.write(packet); await writer.drain()
    control_task = asyncio.create_task(controls())
    injected = False
    try:
        while True:
            packet, message = await asyncio.wait_for(receive(reader), timeout=15)
            if fault and message['kind'] == 'frame' and not injected:
                # Owned test stream only: corrupt metadata without altering H264 pixels.
                message['sequence'] += 1
                body = json.dumps(message).encode()
                packet = struct.pack('>I',len(body))+body
                injected = True
            process.stdin.write(packet); await process.stdin.drain()
            if message['kind'] == 'bye': break
        process.stdin.close()
        code = await asyncio.wait_for(process.wait(), timeout=10)
        # Server receipt is persisted before the TLS EOF.
        await asyncio.wait_for(reader.read(),timeout=8)
    finally:
        control_task.cancel(); await asyncio.gather(control_task,return_exceptions=True)
        if process.returncode is None: process.kill(); await process.wait()
        writer.close()
        try: await writer.wait_closed()
        except (ConnectionError,ssl.SSLError): pass
        server.close(); await server.wait_closed(); log.close()
    probe = json.loads((folder/'probe.json').read_text())
    host = json.loads((folder/'host-session-1.json').read_text())
    summary = {'mode':mode,'probeExitCode':code,'client':probe,'host':host,'tls':service.stats,
        'physicalIPhoneTest':False,'producerSHA256':hashlib.sha256(args.producer.read_bytes()).hexdigest(),
        'probeSHA256':hashlib.sha256(args.probe.read_bytes()).hexdigest()}
    (folder/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({'mode':mode,'passed':probe['passed'],'decoded':probe['decodedFrames'],
        'inputPackets':probe['inputPackets'],'witnessMismatches':probe['pixelWitnessMismatches']}),flush=True)
    if fault:
        control = {'expectedFault':'one incorrect frame header', 'injected':injected,
            'controlPassed':injected and code != 0 and probe['pixelWitnessMismatches']==1 and probe['decodedFrames']>100,
            'environment':'Mac loopback TLS with real H264 pixels'}
        (folder/'negative-control.json').write_text(json.dumps(control,indent=2)+'\n')
        if not control['controlPassed']: raise RuntimeError('Negative control did not detect the injected mismatch')
    elif code or not probe['passed']: raise RuntimeError('Real stream probe failed; inspect bounded local receipts')
    return summary

async def main(args):
    os.environ['HALO_PIXEL_WITNESS']='1'
    if args.negative_control:
        await run(args,'negative-control',fault=True)
        return
    baseline = await run(args,'baseline')
    adaptive = await run(args,'adaptive')
    b,a = baseline['client'],adaptive['client']
    comparison = {'schema':'halo.phase3.stream-comparison/1','environment':'Mac loopback TLS',
        'baselineInputPackets':b['inputPackets'],'adaptiveInputPackets':a['inputPackets'],
        'packetReductionFraction':1-a['inputPackets']/b['inputPackets'],
        'baselineDecodeCadenceHz':b['decodeCallbackCadenceHz'],'adaptiveDecodeCadenceHz':a['decodeCallbackCadenceHz'],
        'baselineWitnessVerifiedFrames':b['decodedFrames'],'adaptiveWitnessVerifiedFrames':a['decodedFrames'],
        'allPixelWitnessesMatched':b['pixelWitnessMismatches']==a['pixelWitnessMismatches']==0,
        'energySavingsMeasured':False,'internetTest':False,'physicalIPhoneTest':False}
    (args.directory/'comparison.json').write_text(json.dumps(comparison,indent=2)+'\n')
    print(json.dumps(comparison),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--producer',type=Path,required=True)
    parser.add_argument('--probe',type=Path,required=True)
    parser.add_argument('--directory',type=Path,required=True)
    parser.add_argument('--duration',type=float,default=42)
    parser.add_argument('--negative-control',action='store_true')
    args=parser.parse_args()
    if not 10 <= args.duration <= 60: parser.error('Choose a bounded duration from 10 to 60 seconds')
    asyncio.run(main(args))
