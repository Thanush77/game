#!/usr/bin/env python3
"""Inject coherency/lifetime defects into copies; require actual Metal test failure."""
import argparse, hashlib, json, shutil, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TEST=Path('Tests/WebKitMetalBufferHostTests.js')
COMMON=Path('RuntimeDeviceProbe/JitFreeMetalBridge.c')
JS=Path('PCGameRuntime/WebKitGuestEngine/WindowsMetal.js')
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--qualification',type=Path,required=True)
    q=p.parse_args().qualification.resolve();report=[]
    controls=[
        ('missing-update-shadow',COMMON,'if(!error && shadow)error=m->write','if(!error && o->buffer_guest)error=m->write'),
        ('missing-commit-copy',COMMON,'bridge->copied_buffers ? buffer->buffer_mapping : 0','0'),
        ('retained-guest-shadow',JS,'this.memory.unmapRange(record.base,Number(record.size),true);','/* deliberately omitted unmap */')]
    for name,source,before,after in controls:
        out=q/'buffer-negative-controls'/name;out.mkdir(parents=True)
        for path in [TEST,*[Path('PCGameRuntime/WebKitGuestEngine')/n for n in ['X64Wasm.js','WindowsRuntime.js','WindowsMetal.js','WindowsRenderCommands.js']]]:
            target=out/path;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/path,target)
        text=(ROOT/source).read_text();expected=2 if name=='missing-commit-copy' else 1
        if text.count(before)!=expected:raise RuntimeError('Exact defect site changed: '+name)
        target=out/source;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(text.replace(before,after))
        tool=q/'metal-host'
        if source==COMMON:
            obj=out/'JitFreeMetalBridge.o'
            cmd=['xcrun','clang','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-DPC_JF_METAL_GAME_TEXTURES=1','-DPC_JF_METAL_GAME_RENDER=1','-I',str(ROOT/'RuntimeDeviceProbe'),'-c',str(target),'-o',str(obj)]
            r=subprocess.run(cmd,capture_output=True,text=True,timeout=60);(out/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
            tool=out/'metal-host'
            r=subprocess.run(['xcrun','clang','-O1','-fsanitize=address,undefined',str(ROOT/'Tests/WebKitMetalHostTool.m'),str(q/'MetalHost.o'),str(obj),str(q/'WebKitMetalPublicProvider.o'),str(q/'WebKitRenderSnapshots.o'),'-framework','Foundation','-framework','Metal','-o',str(tool)],capture_output=True,text=True,timeout=60)
            (out/'link.log').write_text(r.stdout+r.stderr);r.check_returncode()
        r=subprocess.run(['node',str(out/TEST),str(tool),str(out/'result.json')],capture_output=True,text=True,timeout=60)
        (out/'execution.log').write_text(r.stdout+r.stderr);d=json.loads((out/'result.json').read_text())
        if r.returncode!=1 or d.get('passed') is not False or not d.get('error') or d.get('nativeSanitizerOutput'):
            raise RuntimeError('Copied-buffer defect not correctly detected: '+name)
        report.append(dict(name=name,detected=True,source=str(source),mutatedSourceSHA256=hashlib.sha256(target.read_bytes()).hexdigest(),error=d['error']))
    (q/'buffer-negative-controls.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(detected=len(report))))
if __name__=='__main__':main()
