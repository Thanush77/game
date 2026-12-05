#!/usr/bin/env python3
"""Validate the supplied executor attachment without running its bot/main code.

Only the two inspected Python classes execute locally. No Telethon client is
created, no credentials are loaded, and no network/device operation is made.
The exact Swift snippet is type-checked, never signed, installed or launched.
"""
from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attachment',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    out = args.output.resolve(); out.mkdir(parents=True,exist_ok=False)
    files = [args.attachment.resolve(),Path(__file__).resolve(),
             ROOT/'CloudGaming/gameStream/HallowH264Adapter.c',
             ROOT/'CloudGaming/gameStream/HallowH264Adapter.h',
             ROOT/'ThirdParty/downloads/moonlight-common-c-421bd74/src/Limelight.h']
    before = {str(p):sha(p) for p in files}
    report = {'schema':'hallow.supplied-executor-validation/1','status':'INCOMPLETE',
              'startedUTC':datetime.now(timezone.utc).isoformat(),'sourceSHA256':before,
              'telegramContacted':False,'phoneUsed':False,'gameExecuted':False,
              'telegramCPUOrGPUExecution':False,'game120FPSMeasured':False,
              'phoneBudgetMeasured':False}
    lane = False
    try:
        text = args.attachment.read_text()
        encoder = text.split('Pythonimport struct\n',1)[1].split('Step 2:',1)[0]
        worker = text.split('Pythonimport asyncio\n',1)[1].split('Step 3:',1)[0]
        swift = 'import UIKit\n'+text.split('Swiftimport UIKit\n',1)[1].split('Technical Resolution Matrix',1)[0]
        encoder = 'import struct\n'+encoder
        worker = 'import asyncio\n'+worker
        (out/'supplied_encoder.py').write_text(encoder)
        (out/'supplied_worker.py').write_text(worker)
        (out/'supplied_player.swift').write_text(swift)
        encoder_ast,worker_ast = ast.parse(encoder),ast.parse(worker)
        classes = [node for tree in [encoder_ast,worker_ast] for node in tree.body
                   if isinstance(node,ast.ClassDef)]
        require([n.name for n in classes] == ['TelegramH264Encoder','TelegramStatefulExecutor'],
                'unexpected attachment classes; inspect before execution')
        namespace = {'struct':struct,'io':io}
        exec(compile(ast.Module(body=classes,type_ignores=[]),str(args.attachment),'exec'),namespace)
        # The original TelegramClient, handler decorators, main(), imports and
        # credentials are deliberately not executed.
        class NoNetwork:
            def __getattr__(self,name):
                raise AssertionError('unexpected Telegram call in CPU cycle')
        executor = namespace['TelegramStatefulExecutor'](NoNetwork())
        first = executor.execute_cpu_cycle(0)
        changed_input = executor.execute_cpu_cycle(0xffffffff)
        executor.ram_pages['unrelated-test-state'] = b'changed game memory'*32
        changed_memory = executor.execute_cpu_cycle(0)
        require(first == changed_input == changed_memory,'reported input/memory observations differ')
        sequence,length = struct.unpack('>II',first[:8])
        require(sequence == 0 and length == len(first)-8 == 517,'unexpected supplied packet layout')
        nalu = first[8:]
        require(nalu[:5] == b'\0\0\0\1\x65','unexpected supplied NAL prefix')
        (out/'supplied_packet.bin').write_bytes(first)
        (out/'supplied_annex_b.h264').write_bytes(nalu)
        image_size = 1920*1080*4
        image_a = b'\x7f'*image_size
        image_b = image_a[:512]+b'\xe1'*(image_size-512)
        encoded_a = executor.encoder.encode_frame_to_nalu(image_a)
        encoded_b = executor.encoder.encode_frame_to_nalu(image_b)
        require(encoded_a == encoded_b,'reported dropped-pixel observation differs')
        cycle = next(n for n in classes[1].body if isinstance(n,ast.FunctionDef) and n.name=='execute_cpu_cycle')
        cycle_calls = [ast.unparse(n.func) for n in ast.walk(cycle) if isinstance(n,ast.Call)]
        handler = next(n for n in worker_ast.body if isinstance(n,ast.AsyncFunctionDef) and n.name=='handle_start_game')
        packet_reads = sum(isinstance(n,ast.Name) and n.id=='h264_stream_packet' and isinstance(n.ctx,ast.Load)
                           for n in ast.walk(handler))
        require(packet_reads == 0,'packet is consumed by unexpected code')
        report['pythonObservations'] = {
            'inputFlagsChangeOutput':False,'loadedMemoryChangeOutput':False,
            'framebufferBytes':image_size,'discardedFramebufferBytes':image_size-512,
            'changingEveryByteAfter512ChangesOutput':False,'naluBytes':len(nalu),
            'packetBytes':len(first),'generatedPacketReadCountInHandler':packet_reads,
            'executeCPUCalls':cycle_calls,
            'executionLocation':'local Python process on development Mac',
            'topLevelClientAndMainExecuted':False}
        del image_a,image_b
        processes = subprocess.run(['ps','-Ao','comm'],check=True,text=True,capture_output=True).stdout.splitlines()
        require(not any(Path(line.strip()).name in {'xcodebuild','swift-frontend','swiftc','clang','make','cmake','ninja','ld'}
                        for line in processes),'build lane occupied')
        with (ROOT/'Reports/local/wine-pipeline.log').open('a') as stream:
            stream.write('\nHALLOW ATTACHMENT '+datetime.now(timezone.utc).isoformat()+' sole sequential clang/Swift typecheck '+out.name+'\n')
        lane = True
        probe = r'''#include "HallowH264Adapter.h"
#include <assert.h>
#include <stdio.h>
static unsigned char bytes[4096], scratch[HALLOW_H264_MAX_FRAME], output[HALLOW_H264_MAX_FRAME];
int main(int argc,char **argv) {
    assert(argc==2); FILE *file=fopen(argv[1],"rb"); assert(file);
    size_t size=fread(bytes,1,sizeof(bytes),file); assert(feof(file)); assert(!fclose(file));
    LENTRY entry={.data=(char*)bytes,.length=(int)size,.bufferType=BUFFER_TYPE_PICDATA};
    DECODE_UNIT unit={.bufferList=&entry,.fullLength=(int)size,.frameType=FRAME_TYPE_IDR,
                      .frameNumber=0,.presentationTimeUs=1000000};
    HallowH264State state; HallowH264Frame frame; HallowH264Initialize(&state);
    int status=HallowH264Convert(&state,&unit,scratch,sizeof(scratch),output,sizeof(output),&frame);
    assert(status==DR_NEED_IDR && frame.avccLength==0 && !state.spsLength && !state.ppsLength);
    printf("{\"suppliedPacketAccepted\":false,\"spsBytes\":%zu,\"ppsBytes\":%zu,\"resultCode\":%d,\"decoderWasInvoked\":false}\n",state.spsLength,state.ppsLength,status);
    return 0;
}
'''
        (out/'receiver_probe.c').write_text(probe)
        command = ['xcrun','clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g',
                   '-fsanitize=address,undefined','-fno-omit-frame-pointer',
                   '-I',str(ROOT/'CloudGaming/gameStream'),
                   '-I',str(ROOT/'ThirdParty/downloads/moonlight-common-c-421bd74/src'),
                   str(ROOT/'CloudGaming/gameStream/HallowH264Adapter.c'),str(out/'receiver_probe.c'),
                   '-o',str(out/'receiver-probe')]
        built = subprocess.run(command,capture_output=True,text=True,timeout=60)
        (out/'receiver-build.log').write_text(built.stdout+built.stderr)
        require(built.returncode == 0,'receiver probe failed to compile')
        observed = subprocess.run([str(out/'receiver-probe'),str(out/'supplied_annex_b.h264')],
                                  capture_output=True,text=True,timeout=30)
        (out/'receiver-run.log').write_text(observed.stdout+observed.stderr)
        require(observed.returncode == 0,'receiver probe observation failed')
        report['existingReceiver'] = json.loads(observed.stdout)
        sdk = subprocess.run(['xcrun','--sdk','iphoneos','--show-sdk-path'],
                             check=True,capture_output=True,text=True).stdout.strip()
        swift_command = ['xcrun','swiftc','-typecheck','-target','arm64-apple-ios17.0',
                         '-sdk',sdk,'-module-cache-path',str(out/'module-cache'),str(out/'supplied_player.swift')]
        checked = subprocess.run(swift_command,capture_output=True,text=True,timeout=120)
        diagnostics = checked.stdout+checked.stderr
        (out/'swift-typecheck.log').write_text(diagnostics)
        report['swift'] = {'typecheckExitCode':checked.returncode,'compiled':checked.returncode==0,
                           'errorLines':[line for line in diagnostics.splitlines() if ': error:' in line],
                           'command':swift_command}
        require(checked.returncode != 0,'attachment unexpectedly typechecks; inspect revised source')
        require(all(sha(Path(name))==digest for name,digest in before.items()),'original source changed')
        report.update(status='VALIDATED_ATTACHMENT_DOES_NOT_IMPLEMENT_CLAIMED_EXECUTOR',
                      originalSourcesUnchanged=True,
                      artifactSHA256={p.name:sha(p) for p in out.iterdir() if p.is_file()})
    finally:
        if lane:
            with (ROOT/'Reports/local/wine-pipeline.log').open('a') as stream:
                stream.write('HALLOW ATTACHMENT DONE '+report['status']+' lane released\n')
        report['completedUTC'] = datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ['sourceSHA256','artifactSHA256']},indent=2))


if __name__ == '__main__':
    main()
