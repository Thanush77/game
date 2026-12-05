#!/usr/bin/env python3
"""Repeat a timed-out Mac WebKit stage with unchanged, verified CPU evidence.

Only the Mac window/activity harness may change. All guest code, tests,
oracles, native services and every injected-defect artifact must still match.
The failed run is preserved; recovery writes a fresh qualification directory.
"""
import argparse
import ast
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import probe_webkit_x64_translator as Q
from stage_webkit_windows_fixture import stage

ROOT=Q.ROOT
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok,label):
    if not ok:raise RuntimeError('WebKit recovery rejected: '+label)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous-validation',type=Path,required=True)
    parser.add_argument('--previous-harness',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--module-cache',type=Path,required=True)
    args=parser.parse_args();previous=args.previous_validation.resolve();old=previous.parent
    frozen=json.loads(previous.read_text());out=args.output.resolve()
    require(not out.exists(),'fresh output directory required')
    require(frozen['status']=='FAILED' and json.loads((old/'webkit-result.json').read_text()).get('error')=='Probe timeout',
            'only the WebKit deadline failed')
    require(sha(args.previous_harness)==frozen['sources'][str(Q.HARNESS)],'original harness witness')
    for name,digest in frozen['sources'].items():
        if name!=str(Q.HARNESS):require(sha(ROOT/name)==digest,'unchanged CPU/native source '+name)
    node=json.loads((old/'node-result.json').read_text())
    require(node==frozen['node'] and node.get('passed') is True and node.get('failures')==[] and
            node['checks']>=76200 and len(node['groups'])==23,'passing frozen Node result')
    vectors=json.loads((old/'native-vectors.json').read_text())
    require(vectors==json.loads((old/'native-execution.log').read_text()),'native vectors match actual oracle output')
    for key,count in [('case',2688),('simdCase',6784),('byteTestCase',128),('loaderCase',2112)]:
        require(vectors[key+'Count']==count and len(vectors[key+'s'])==count,'native reference count '+key)
    native=json.loads((old/'native-file-execution.log').read_text())
    require(native==frozen['nativeFiles'] and native.get('passed') is True and native['checks']>=246 and
            native['liveHandles']==0,'passing native file sanitizer evidence')
    tree=ast.parse((ROOT/'Scripts/probe_webkit_x64_translator.py').read_text())
    controls=next(ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n,ast.Assign) and
                  any(isinstance(t,ast.Name) and t.id=='controls' for t in n.targets))
    require(len(controls)==35 and {c['name'] for c in frozen['negativeControls']}==set(controls),'complete unchanged failure matrix')
    files=[Q.ENGINE,Q.WINDOWS,Q.PROCESS,Q.THREADS,Q.TEST]
    for recorded in frozen['negativeControls']:
        label=recorded['name'];target=old/'negative-controls'/label;before,after=controls[label];changed=[]
        for name in files:
            source=(ROOT/name).read_text();actual=(target/name).read_text()
            if actual!=source:
                require(source.count(before)==1 and actual==source.replace(before,after),'exact intended injected defect '+label)
                changed.append(name)
        result=json.loads((target/'result.json').read_text())
        require(len(changed)==1 and recorded['detected'] is True and result.get('passed') is False and
                result['failures']==recorded['failures'] and result['failures'],'detected defect '+label)
    out.mkdir(parents=True)
    report=copy.deepcopy(frozen);report.pop('error',None)
    report.update(status='STARTED',startedUTC=datetime.now(timezone.utc).isoformat())
    report['sources'][str(Q.HARNESS)]=sha(ROOT/Q.HARNESS)
    report['sources'][str(Path(__file__).resolve().relative_to(ROOT))]=sha(Path(__file__).resolve())
    report['cpuEvidenceReuse']={'previousValidation':str(previous),'previousValidationSHA256':sha(previous),
        'nodeResultSHA256':sha(old/'node-result.json'),'nativeVectorsSHA256':sha(old/'native-vectors.json'),
        'nativeFileResultSHA256':sha(old/'native-file-execution.log'),'negativeControls':35,
        'onlyExistingSourceChanged':str(Q.HARNESS),'reason':'Mac WebKit timeout; guest/native sources unchanged'}
    def save():(out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    def run(command,log):
        r=subprocess.run(list(map(str,command)),capture_output=True,text=True,timeout=300)
        (out/log).write_text(r.stdout+r.stderr);r.check_returncode();return r
    save()
    try:
        require(stage(out)==frozen['windowsFixtures'],'same pinned Windows resources')
        shutil.copyfile(old/'native-vectors.json',out/'native-vectors.json')
        shutil.copyfile(old/'node-result.json',out/'node-result.json')
        shutil.copyfile(old/'wine-clock.o',out/'wine-clock.o')
        for source,target in [(Q.ENGINE,'engine.js'),(Q.WINDOWS,'windows.js'),(Q.PROCESS,'process.js'),
                              (Q.THREADS,'threads.js'),(Q.TEST,'tests.js')]:shutil.copyfile(ROOT/source,out/target)
        shutil.copyfile(old/'index.html',out/'index.html')
        resource=subprocess.check_output(['xcrun','clang','--print-resource-dir'],text=True).strip()
        sanitizer=Path(resource)/'lib/darwin/libclang_rt.ubsan_osx_dynamic.dylib'
        run(['xcrun','swiftc','-parse-as-library','-O','-sanitize=address','-module-cache-path',args.module_cache,
             '-import-objc-header',ROOT/Q.IMPORTS,ROOT/Q.HARNESS,ROOT/Q.HOST_SERVICE,ROOT/Q.FILE_HOST,out/'wine-clock.o',sanitizer,
             '-Xlinker','-rpath','-Xlinker',sanitizer.parent,'-framework','AppKit','-framework','WebKit','-o',out/'webkit-probe'],
            'webkit-build.log')
        run([out/'webkit-probe',out,out/'webkit-result.json'],'webkit-execution.log')
        log=(out/'webkit-execution.log').read_text()
        require('runtime error:' not in log and 'ERROR: AddressSanitizer' not in log,'clean native boundary sanitizers')
        result=json.loads((out/'webkit-result.json').read_text())
        require(result.get('passed') is True and result.get('failures')==[] and result['checks']==node['checks']-3 and
                [(g['name'],g['checks']) for g in result['groups']]==[(g['name'],g['checks']+
                    (5 if g['name']=='async native host boundary, rejection and atomic completion' else
                     -8 if g['name']=='Windows PE reads real sandbox files through Wine entry points' else 0)) for g in node['groups']],
                'complete WebKit suite and identical case coverage')
        for name in ['nativeReferenceCases','nativeSIMDReferenceCases','nativeByteTestReferenceCases','nativeLoaderReferenceCases']:
            require(result[name]==node[name],'same CPU vectors '+name)
        for name in ['windowsComponent','windowsFiles','windowsMemory','virtualMemory','windowsProcess','windowsTLS',
                     'windowsIdentity','windowsHeap','loaderInstructions','windowsNls','windowsThreads','windowsWin32Threads']:
            require(result[name]['passed'] is True,'WebKit component '+name)
        for key,value in [('nativeHostBoundaryTested',True),('nativeHostServiceHandled',41),('nativeHostServiceRejected',1),
            ('ntClockRequests',26),('ntCounterCalls',14),('ntSystemTimeCalls',10),('ntFileRequests',14),('ntFileOpens',2),
            ('ntFileReads',6),('ntFileCloses',2),('ntFileBytes',18),('ntFileLiveHandles',0)]:require(result.get(key)==value,key)
        require(all(sha(ROOT/name)==digest for name,digest in report['sources'].items()),'frozen final sources')
        report.update(status='HOST_QUALIFIED',webkit=result);save()
        print(json.dumps({'status':report['status'],'checks':result['checks'],'negativeControls':35,'cpuEvidenceReused':True}))
    except Exception as error:
        report.update(status='FAILED',error=str(error));save();raise

if __name__=='__main__':main()
