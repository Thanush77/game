#!/usr/bin/env python3
"""Exercise the complete LibreQuake title locally; no phone or FPS qualification."""
import argparse
import ctypes as C
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
import zlib

ROOT=Path(__file__).resolve().parents[1]
REV='67db338ff4d27fdbcead61d4e54938d758ae62cb'
ASSETS={'pak0.pak':'08018cb7fc66908881dbae75fbf691125d3f3524fcfddc5c579e8e8877d46382',
        'pak1.pak':'0123a39fe034a93cc69ff033f1f707a49d1f64c91833368d38d9a0c70892fe54'}


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


class Snapshot(C.Structure):
    _fields_=[(n,C.c_uint64) for n in ('steps','frames','duplicate_frames','audio_frames','nonzero_audio_samples')]+[
        (n,C.c_uint32) for n in ('width','height','active','connected')]+[
        ('server_time',C.c_double),('origin',C.c_float*3),('angles',C.c_float*3),('health',C.c_float),('map',C.c_char*64)]


def png(path,raw,w,h):
    rgb=bytearray()
    for y in range(h):
        rgb.append(0)
        for x in range(w):
            v=struct.unpack_from('<H',raw,2*(y*w+x))[0]
            rgb.extend(((v>>11)*255//31,((v>>5)&63)*255//63,(v&31)*255//31))
    def chunk(tag,data):return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(rgb))+chunk(b'IEND',b''))


def child(a):
    out=a.output.resolve();lib=C.CDLL(str(out/'libjsnow_title.dylib'))
    profile=json.loads((a.core_build/'receipt.json').read_text())
    native=profile.get('gameLogic')=='baked-native-gameplay-blocks'
    lib.jn_title_open.argtypes=[C.c_char_p,C.c_char_p,C.c_uint]
    lib.jn_title_step.argtypes=[C.c_uint16,C.c_int16,C.c_int16,C.c_int16,C.c_int16]
    lib.jn_title_command.argtypes=[C.c_char_p]
    lib.jn_title_snapshot.argtypes=[C.POINTER(Snapshot)]
    lib.jn_title_pixels.restype=C.POINTER(C.c_uint16)
    lib.jn_title_error.restype=C.c_char_p
    saves=a.save_directory.resolve() if a.save_directory else out/'saves'
    saves.mkdir();records=[];timings=[]
    result={'status':'INCOMPLETE','game':'LibreQuake v0.09-beta full','runtime':profile.get('gameLogic','native-source-engine with original QuakeC interpreter baseline'),
            'phoneUsed':False,'liveTelegram':False,'phase0Complete':False,'bakedGameQualified':False,
            'displayFPSQualified':False,'phone10PercentQualified':False,'fiveHourHeatQualified':False,
            'virtualStepRate':120,'snapshots':records,'stepTimings':timings}
    def check(code):
        if code!=0:raise RuntimeError((lib.jn_title_error() or b'Host contract failed').decode(errors='replace'))
    def command(s):check(lib.jn_title_command(s.encode()))
    def advance(n,buttons=0,mx=0,my=0,lx=0,ly=0):
        wall=time.monotonic();cpu=time.process_time()
        for _ in range(n):check(lib.jn_title_step(buttons,mx,my,lx,ly))
        timings.append({'calls':n,'wallSeconds':time.monotonic()-wall,'cpuSeconds':time.process_time()-cpu,'unpaced':True})
    def snapshot(label):
        s=Snapshot();check(lib.jn_title_snapshot(C.byref(s)))
        values={n:(list(getattr(s,n)) if n in ('origin','angles') else getattr(s,n).decode() if n=='map' else getattr(s,n)) for n,_ in Snapshot._fields_}
        values['label']=label
        values['nativeGameplayStatements']=C.c_ulonglong.in_dll(lib,'jn_qc_native_statement_count').value if native else 0
        values['verifiedBakedProgramLoads']=C.c_uint.in_dll(lib,'jn_qc_verified_program_loads').value if native else 0
        if s.frames:
            raw=C.string_at(lib.jn_title_pixels(),s.width*s.height*2)
            (out/(label+'.rgb565')).write_bytes(raw);png(out/(label+'.png'),raw,s.width,s.height)
            values['frameSHA256']=hashlib.sha256(raw).hexdigest()
        records.append(values);return values
    try:
        if native:
            from jsnow_qc_bake import read_pak_member
            data=read_pak_member(a.content/'pak0.pak','progs.dat')
            verify=lib.jn_qc_program_matches;verify.argtypes=[C.c_void_p,C.c_size_t]
            cases=[('exact',data,1),('changed',data[:-1]+bytes([data[-1]^1]),0),('truncated',data[:-1],0),('extra',data+b'\0',0)]
            for label,value,expected in cases:
                if verify(value,len(value))!=expected:raise ValueError('Baked program binding '+label)
            if verify(None,len(data))!=0:raise ValueError('Null baked program accepted')
            result['programBindingControls']=[label for label,_,_ in cases]+['null']
        check(lib.jn_title_open(os.fsencode(a.content.resolve()/'pak0.pak'),os.fsencode(saves),120))
        command('stopdemo\nmap start');advance(180);first=snapshot('start-map')
        if not first['active'] or first['connected']!=4 or first['map']!='start':raise ValueError('Original first scene not active')
        command('map lq_e0m1');advance(180);spawn=snapshot('combat-spawn')
        if spawn['map']!='lq_e0m1' or not spawn['active'] or spawn['connected']!=4:raise ValueError('Original combat map not active')
        advance(120,my=-26000);moved=snapshot('moved')
        distance=sum((x-y)**2 for x,y in zip(moved['origin'],spawn['origin']))**0.5
        if distance<1:raise ValueError('Real input did not move the player')
        advance(40,lx=22000);turned=snapshot('turned')
        if abs(turned['angles'][1]-moved['angles'][1])<1:raise ValueError('Real input did not turn view')
        advance(60,buttons=1<<13);fired=snapshot('fired')
        if fired['nonzero_audio_samples']<=0:raise ValueError('No nonzero game audio produced')
        command('save jsnow_slot');advance(1);saved=snapshot('saved')
        files=list(saves.rglob('jsnow_slot.sav'))
        if len(files)!=1 or files[0].stat().st_size<100:raise ValueError('Original game save not produced')
        result['saveSHA256']=sha(files[0]);result['savePath']=str(files[0].relative_to(saves))
        advance(120,my=-26000);after=snapshot('after-save-moved')
        if sum((x-y)**2 for x,y in zip(after['origin'],saved['origin']))**0.5<16:raise ValueError('Second movement did not change persistent player state')
        command('load jsnow_slot');advance(8);restored=snapshot('restored')
        if restored['map']!=saved['map'] or sum((x-y)**2 for x,y in zip(restored['origin'],saved['origin']))**0.5>3:raise ValueError('Original save did not restore player state')
        if native and (restored['nativeGameplayStatements']==0 or restored['verifiedBakedProgramLoads']<3):raise ValueError('Prepared native game path was not used')
        result.update(status=('ACTUAL_OFFLINE_NATIVE_GAMEPLAY_FIRST_SCENES_INPUT_AUDIO_AND_LOCAL_SAVE_VERIFIED_NOT_PHONE_OR_FPS' if native else 'ACTUAL_NATIVE_TITLE_FIRST_SCENE_INPUT_AUDIO_AND_LOCAL_SAVE_BASELINE_VERIFIED_NOT_PHONE_OR_FPS'),
                      gameExecuted=True,inputMovementDistance=distance,
                      saveRestored=True,distinctCapturedFrames=len({s.get('frameSHA256') for s in records}))
        check(lib.jn_title_close())
    except BaseException as e:
        result['failure']=type(e).__name__+': '+str(e)
        raise
    finally:(out/'gameplay-baseline.json').write_text(json.dumps(result,indent=2)+'\n')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('core-build','content','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--save-directory',type=Path)
    p.add_argument('--child',action='store_true');a=p.parse_args()
    if a.child:child(a);return
    active=subprocess.check_output(['ps','-Ao','comm'],text=True).splitlines()
    if any(Path(n.strip()).name in {'make','cmake','clang','clang++','swiftc','swift-frontend','xcodebuild','ld'} for n in active):raise ValueError('Build lane occupied')
    core=a.core_build.resolve();build=json.loads((core/'receipt.json').read_text())
    if build['status']!='PHASE0_NATIVE_SOURCE_CORE_BUILT_NOT_GAMEPLAY' or build['target']!='macos':raise ValueError('Qualified Mac build required')
    for n,h in build['sourceSHA256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Core source changed')
    if sha(core/'libjsnow_phase0.a')!=build['librarySHA256']:raise ValueError('Core library changed')
    for n,h in ASSETS.items():
        if sha(a.content/n)!=h:raise ValueError('Pinned complete-game asset mismatch')
    source=ROOT/'ThirdParty/downloads/jsnow-phase0-tyrquake'/('tyrquake-'+REV)
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'commands':[],
             'sourceSHA256':{str(n.relative_to(ROOT)):sha(n) for n in [Path(__file__).resolve(),ROOT/'jsnow/Phase0/TitleHost.c',ROOT/'jsnow/Phase0/TitleHost.h']},
             'coreReceiptSHA256':sha(core/'receipt.json'),'originalAssetSHA256':ASSETS,
             'phoneUsed':False,'liveTelegram':False,'fps120Qualified':False,'phase0Complete':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW PHASE0 MAC TITLE sole build/process '+out.name+'\n')
    def run(command,label,timeout):
        command=list(map(str,command));receipt['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as so,(out/(label+'.stderr')).open('w') as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,timeout=timeout,check=True)
    try:
        run(['xcrun','clang','-target','x86_64-apple-macos14.0','-std=gnu11','-O2','-fno-strict-aliasing','-fPIC','-dynamiclib',
             '-DHAVE_STDINT_H','-DHAVE_INTTYPES_H','-D__LIBRETRO__','-DNQ_HACK','-Wall','-Wextra','-Werror',
             '-I'+str(source/'common'),'-I'+str(source/'libretro-common/include'),ROOT/'jsnow/Phase0/TitleHost.c',core/'libjsnow_phase0.a',
             '-framework','CoreFoundation','-o',out/'libjsnow_title.dylib'],'host-build',60)
        child_command=[sys.executable,Path(__file__).resolve(),'--child','--core-build',core,'--content',a.content.resolve(),'--output',out]
        if a.save_directory:child_command += ['--save-directory',a.save_directory.resolve()]
        run(child_command,'original-title',90)
        result=json.loads((out/'gameplay-baseline.json').read_text())
        if result.get('failure') or result.get('saveRestored') is not True:raise ValueError('Title baseline incomplete')
        receipt.update(status=result['status'],gameExecuted=True,gameplayBaselineSHA256=sha(out/'gameplay-baseline.json'),librarySHA256=sha(out/'libjsnow_title.dylib'))
        for n,h in receipt['sourceSHA256'].items():
            if sha(ROOT/n)!=h:raise ValueError('Source changed during run')
        for n,h in ASSETS.items():
            if sha(a.content/n)!=h:raise ValueError('Original asset changed during run')
    except BaseException as e:
        receipt['failure']=type(e).__name__+': '+str(e);raise
    finally:
        receipt['finishedUTC']=datetime.now(timezone.utc).isoformat();(out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW PHASE0 MAC TITLE DONE '+receipt['status']+' lane released\n')
    print(json.dumps({'status':receipt['status'],'output':str(out)}))


if __name__=='__main__':main()
