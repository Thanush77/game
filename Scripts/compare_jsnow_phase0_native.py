#!/usr/bin/env python3
"""Compare real gameplay under the original interpreter and offline native bake."""
import argparse
from datetime import datetime,timezone
import hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('baseline','native','content','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    # Both runs see exactly the same save-path string. Otherwise the engine's
    # real on-screen "Saving to ..." notification correctly changes pixels.
    shared=out/'shared-saves';results={};commands=[]
    receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'phoneUsed':False,
             'liveTelegram':False,'phase0Complete':False,'fps120Qualified':False,
             'sourceSHA256':{str(Path(__file__).resolve().relative_to(ROOT)):sha(Path(__file__).resolve())},'commands':commands}
    try:
        for label,build in [('baseline',a.baseline),('native',a.native)]:
            target=out/label
            command=[sys.executable,str(ROOT/'Scripts/run_jsnow_phase0_mac.py'),'--core-build',str(build.resolve()),
                     '--content',str(a.content.resolve()),'--output',str(target),'--save-directory',str(shared)]
            commands.append(command)
            with (out/(label+'.stdout')).open('w') as so,(out/(label+'.stderr')).open('w') as se:
                subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,timeout=120,check=True)
            results[label]=json.loads((target/'gameplay-baseline.json').read_text())
            shared.rename(target/'saves') # Preserve the first run; no shared cache/save reuse.
        left=results['baseline'];right=results['native']
        fields=['label','map','origin','angles','health','server_time','steps','frames','duplicate_frames',
                'audio_frames','nonzero_audio_samples','frameSHA256']
        if len(left['snapshots'])!=8 or len(right['snapshots'])!=8:raise ValueError('Incomplete title scenario')
        matched=[]
        for baseline,native in zip(left['snapshots'],right['snapshots']):
            difference={k:[baseline[k],native[k]] for k in fields if baseline[k]!=native[k]}
            if difference:raise ValueError('Observed behavior differs at '+baseline['label']+': '+json.dumps(difference))
            if baseline['nativeGameplayStatements']!=0 or native['nativeGameplayStatements']<=0:raise ValueError('Execution path not distinguished')
            matched.append(baseline['label'])
        if left['saveSHA256']!=right['saveSHA256']:raise ValueError('Original game saves differ')
        if right['programBindingControls']!=['exact','changed','truncated','extra','null']:raise ValueError('Baked content binding controls incomplete')
        receipt.update(status='ACTUAL_GAME_NATIVE_BAKE_MATCHES_INTERPRETER_STATE_PIXELS_AND_SAVE_ON_OBSERVED_SCENARIO_NOT_PHONE_OR_FPS',
                       matchedSnapshots=matched,matchedFields=fields,saveBytesMatch=True,
                       nativeGameplayStatements=right['snapshots'][-1]['nativeGameplayStatements'],
                       verifiedOriginalProgramLoads=right['snapshots'][-1]['verifiedBakedProgramLoads'],
                       scope='Eight captured states/pixel buffers and one complete local save; not all game paths, all levels or performance',
                       receiptSHA256={str((out/label/'receipt.json').relative_to(ROOT)):sha(out/label/'receipt.json') for label in results})
    except BaseException as e:receipt['failure']=type(e).__name__+': '+str(e);raise
    finally:
        receipt['finishedUTC']=datetime.now(timezone.utc).isoformat();(out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({'status':receipt['status'],'matchedSnapshots':len(receipt['matchedSnapshots']),'nativeGameplayStatements':receipt['nativeGameplayStatements']}))


if __name__=='__main__':main()
