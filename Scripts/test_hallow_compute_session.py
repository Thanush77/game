#!/usr/bin/env python3
"""Exercise the real compute producer over loopback TLS: ordered input, pause, exit and reuse."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import secrets
import ssl
import struct
import subprocess
import sys
import time
import build_hallow_gamestream as core
from test_hallow_compute_probe import decoder_batches

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"CloudGaming/nativeArena"))
from tls_server import ArenaServer,create_identity,receive


def packet(kind,seq=0,x=0):
    value=dict(kind=kind,sequence=seq,inputSequence=0,sentAt=time.monotonic(),pts=0,
               x=x,y=0,width=0,height=0,data="",sps="",pps="",token="")
    data=json.dumps(value).encode();return struct.pack(">I",len(data))+data


async def exercise(worker,folder):
    cert,key,fingerprint=create_identity(folder,"127.0.0.1")
    server_context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);server_context.minimum_version=ssl.TLSVersion.TLSv1_2
    server_context.load_cert_chain(cert,key)
    client_context=ssl.create_default_context(cafile=str(cert));client_context.minimum_version=ssl.TLSVersion.TLSv1_2
    token=secrets.token_hex(32)
    service=ArenaServer(worker,folder,token,width=640,fps=30,duration=12)
    server=await asyncio.start_server(service.connection,"127.0.0.1",0,ssl=server_context,limit=3_000_004)
    port=server.sockets[0].getsockname()[1]
    async def connection(authorized=True):
        reader,writer=await asyncio.open_connection("127.0.0.1",port,ssl=client_context,server_hostname="127.0.0.1",limit=3_000_004)
        actual=hashlib.sha256(writer.get_extra_info("ssl_object").getpeercert(binary_form=True)).hexdigest()
        if actual!=fingerprint: raise RuntimeError("TLS pin mismatch")
        payload=json.dumps({"kind":"hello","token":token if authorized else "0"*64}).encode()
        writer.write(struct.pack(">I",len(payload))+payload);await writer.drain()
        return reader,writer
    async def retired():
        deadline=time.monotonic()+8
        while service.active and time.monotonic()<deadline: await asyncio.sleep(.02)
        if service.active: raise RuntimeError("Producer/session did not retire")
    def host(number):
        path=folder/f"host-session-{number}.json"
        if not path.is_file(): raise RuntimeError("Missing clean producer report")
        return json.loads(path.read_text())
    frames=[];writers=[]
    try:
        # Authentication must fail before starting a worker.
        bad_reader,bad_writer=await connection(False);writers.append(bad_writer)
        if await asyncio.wait_for(bad_reader.read(1),5): raise RuntimeError("Unauthorized stream accepted")
        bad_writer.close();await bad_writer.wait_closed()
        if service.stats["authorizedSessions"]!=0: raise RuntimeError("Unauthorized producer started")
        reader,writer=await connection();writers.append(writer)
        async def collect(sequence,count,paused=None):
            result=[];deadline=time.monotonic()+15
            while len(result)<count:
                _,message=await asyncio.wait_for(receive(reader),max(.1,deadline-time.monotonic()))
                if message["kind"]!="frame": raise RuntimeError("Stream ended before control applied")
                if message["sequence"]!=len(frames)+1: raise RuntimeError("Out-of-order frame")
                frames.append(message)
                if message["inputSequence"]==sequence:
                    if paused is not None and message["y"]!=int(paused): raise RuntimeError("Pause state mismatch")
                    result.append(message)
                if len(frames)>240: raise RuntimeError("Session frame bound")
            return result
        await collect(0,5)
        writer.write(packet("input",1,1000));await writer.drain()
        moved=await collect(1,12)
        if moved[-1]["x"]<=moved[0]["x"]: raise RuntimeError("Ordered live input failed to move worker scene")
        writer.write(packet("pause",2));await writer.drain()
        paused=await collect(2,10,True)
        if len({f["x"] for f in paused})!=1: raise RuntimeError("Movement continued while paused")
        writer.write(packet("input",3,1000));writer.write(packet("input",2,-1000));await writer.drain()
        paused_input=await collect(3,8,True)
        if {f["x"] for f in paused_input}!={paused[-1]["x"]}: raise RuntimeError("Input changed paused game state")
        writer.write(packet("resume",4));await writer.drain();await collect(4,5,False)
        writer.write(packet("input",5,-1000));await writer.drain()
        resumed=await collect(5,15,False)
        if resumed[-1]["x"]>=resumed[0]["x"]: raise RuntimeError("Resume/input did not reverse scene movement")
        # Active session cannot be replaced by another authorized client.
        other_reader,other_writer=await connection();writers.append(other_writer)
        if await asyncio.wait_for(other_reader.read(1),5): raise RuntimeError("Concurrent client admitted")
        other_writer.close();await other_writer.wait_closed()
        writer.write(packet("bye"));await writer.drain()
        # Queued frames before close are allowed; bound their count and bytes.
        while True:
            try:
                _,message=await asyncio.wait_for(receive(reader),8)
                if message["kind"]=="frame": frames.append(message)
                if len(frames)>240: raise RuntimeError("Exit drain frame bound")
            except asyncio.IncompleteReadError: break
        writer.close();await writer.wait_closed();await retired()
        first=host(1)
        if (first["pauseCount"],first["resumeCount"],first["inputEvents"])!=(1,1,5): raise RuntimeError("Worker lifecycle event receipt mismatch")
        if first["finishReason"]!="input-eof" or first["inputMovementFrames"]<20: raise RuntimeError("Exit did not cleanly stop real compute worker")
        trace=first["controlTrace"]
        byframe={f["frame"]:f for f in trace}
        for f in paused+paused_input:
            if not byframe[f["sequence"]]["paused"]: raise RuntimeError("Worker pause trace mismatch")
        if len({byframe[f["sequence"]]["gpuImageHash"] for f in paused+paused_input})!=1:
            raise RuntimeError("Actual GPU pixels changed while paused")
        if len({byframe[f["sequence"]]["gpuImageHash"] for f in moved+resumed})<3:
            raise RuntimeError("Live controls did not change actual GPU images")
        # A new session on the same bridge starts independently; abrupt EOF cleans up.
        second_reader,second_writer=await connection();writers.append(second_writer)
        for _ in range(8):
            _,frame=await asyncio.wait_for(receive(second_reader),15)
            if frame["kind"]!="frame" or frame["inputSequence"]!=0 or frame["x"]!=0: raise RuntimeError("Session state leaked into reconnect")
        second_writer.close();await second_writer.wait_closed();await retired();second=host(2)
        if second["finishReason"]!="input-eof" or second["inputMovementFrames"] or second["inputEvents"]:
            raise RuntimeError("Disconnect/reconnect cleanup failed")
        # Malformed length closes the authenticated session; worker still reports EOF.
        third_reader,third_writer=await connection();writers.append(third_writer)
        _,frame=await asyncio.wait_for(receive(third_reader),15)
        third_writer.write(struct.pack(">I",4097));await third_writer.drain()
        await asyncio.wait_for(third_reader.read(),8)
        third_writer.close();await third_writer.wait_closed();await retired();third=host(3)
        if third["finishReason"]!="input-eof": raise RuntimeError("Malformed-input cleanup failed")
        if service.stats["rejectedInputs"]!=1 or service.stats["rejectedSessions"]!=2 or service.stats["authorizedSessions"]!=3:
            raise RuntimeError("Bridge rejection accounting mismatch")
        return {"tlsVersion":service.stats["tlsVersion"],"cipher":service.stats["cipher"],"certificatePinMatched":True,
                "wrongTokenRejected":True,"secondActiveClientRejected":True,"staleSequenceRejected":True,
                "liveInputChangesGpuPixels":True,"pauseFreezesGpuPixels":True,"resumeRestoresMovement":True,
                "exitRetiresWorker":True,"disconnectAndFreshSession":True,"invalidLengthClosesSession":True,
                "bridgeStats":service.stats,"sessions":[first,second,third]},frames
    finally:
        for writer in writers:
            writer.close()
            try: await writer.wait_closed()
            except (ConnectionError,ssl.SSLError): pass
        server.close();await server.wait_closed()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--worker-receipt",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    previous=json.loads(a.worker_receipt.read_text());source=previous["sourceSHA256"]
    if previous.get("status")!="LOCAL_FUNCTIONAL_PASS": raise SystemExit("Qualified worker required")
    for name,digest in source.items():
        if core.sha(ROOT/name)!=digest: raise SystemExit("Worker source changed: "+name)
    worker=a.worker_receipt.resolve().parent/"compute-probe-host"
    if core.sha(worker)!=previous["artifactSHA256"][worker.name]: raise SystemExit("Worker binary seal mismatch")
    decoder=ROOT/"Reports/local/hallow-worker-20261024/h264-adapter-v3/hardware-decode-probe"
    decoder_receipt=json.loads(decoder.with_name("receipt.json").read_text())
    if core.sha(decoder)!=decoder_receipt["artifactSHA256"][decoder.name]: raise SystemExit("Hardware decoder binary seal mismatch")
    own=[Path(__file__).resolve(),ROOT/"CloudGaming/nativeArena/tls_server.py"]
    inputs={**source,**{str(n.relative_to(ROOT)):core.sha(n) for n in own}}
    folder=a.output.resolve();folder.mkdir(parents=True,exist_ok=False)
    report={"status":"INCOMPLETE","scope":"Real local TLS + Intel Mac compute/hardware video; no Cocoon/GTA/iPhone",
            "sourceSHA256":inputs,"workerSHA256":core.sha(worker),"decoderSHA256":core.sha(decoder),"phoneUsed":False,"cocoonExecution":False,"gtaGameplay":False}
    try:
        report["interactive"],frames=asyncio.run(exercise(worker,folder/"tls"))
        decoded=[]
        for index,batch in enumerate(decoder_batches(frames)):
            path=folder/f"frames-{index}.json";path.write_text(json.dumps(batch))
            with (folder/f"decoded-{index}.json").open("w") as log:
                subprocess.run([str(decoder),str(path)],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
            decoded.append(json.loads((folder/f"decoded-{index}.json").read_text()))
        if sum(x["hardwareDecodedFrames"] for x in decoded)!=len(frames) or any(x["decodeErrors"] for x in decoded): raise RuntimeError("Hardware decode verification failed")
        report["liveTLSFramesCaptured"]=len(frames);report["hardwareDecode"]=decoded
        report["artifactSHA256"]={str(p.relative_to(folder)):core.sha(p) for p in folder.glob("*.json")}
        if any(core.sha(ROOT/n)!=h for n,h in inputs.items()): raise RuntimeError("Source changed during session qualification")
        report["status"]="LOCAL_INTERACTIVE_COMPUTE_TLS_PASS"
        report["limits"]=["Loopback TLS and Mac Metal, not provider/CUDA", "Original geometry, not AAA runtime", "Decode is a subsequent verification phase; no input-to-photon or phone-load measurement", "No audio implementation in this compute probe"]
    except Exception as error: report["status"]="FAILED";report["error"]=str(error);raise
    finally: (folder/"receipt.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"status":report["status"],"frames":len(frames),"controls":"input/pause/resume/exit/disconnect/reconnect","receipt":str(folder/"receipt.json")}))


if __name__=="__main__": main()
