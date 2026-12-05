#!/usr/bin/env python3
"""Compare one original x64 loop in native code, Unicorn TCI and WKWebView WASM.

Research only: no game code, arbitrary x64 translator, Windows or graphics
integration. Does not edit the app/project, prepare JIT, or drive the iPhone.
"""
import argparse
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import threading

ROOT = Path(__file__).resolve().parents[1]
CODE = bytes.fromhex('89f889f185c9740f69c00d661900055ff36e3cffc975f1c3')
TCI_COMMIT = 'e3f075a62742913bb734a55a474aec65c9e5745e'
TCI_ARCHIVE_SHA256 = '8fc2c77d05d52a5cfb288e82dd4636d07f1f868ea385bb9afec9f715b7c9c4bd'
VECTORS = [(0,0),(1,1),(17,31),(0xffffffff,10000),(17,500000),(17,2000000)]


def expected(seed, count):
    # Affine exponentiation gives the exact 32-bit result without timing a
    # second O(n) interpreter inside the measured browser loop.
    factor, increment, accumulated_factor, accumulated_increment = 1664525, 1013904223, 1, 0
    while count:
        if count & 1:
            accumulated_increment = (factor * accumulated_increment + increment) & 0xffffffff
            accumulated_factor = (factor * accumulated_factor) & 0xffffffff
        increment = (factor * increment + increment) & 0xffffffff
        factor = (factor * factor) & 0xffffffff
        count >>= 1
    return (accumulated_factor * seed + accumulated_increment) & 0xffffffff


def qualify_cases(cases, browser=False):
    if not isinstance(cases,list) or len(cases)!=len(VECTORS):
        raise RuntimeError('Expected exactly six original workload vectors')
    for actual,(seed,count) in zip(cases,VECTORS):
        fields=dict(seed=seed,iterations=count,value=expected(seed,count))
        if browser: fields['expected']=fields['value']
        if not isinstance(actual,dict) or any(type(actual.get(k)) is not int or actual[k]!=v for k,v in fields.items()):
            raise RuntimeError('Workload vector or reference result mismatch')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'Reports/local/cold-start-research-20261004/webkit')
    args = parser.parse_args()
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    engine = ROOT/'ThirdParty/build/unicorn-tci-current-mac'
    archive_sha=hashlib.sha256((engine/'libunicorn.a').read_bytes()).hexdigest()
    source_commit=subprocess.check_output(['git','-C',str(ROOT/'ThirdParty/downloads/unicorn-tci-current'),'rev-parse','HEAD'],text=True).strip()
    if archive_sha!=TCI_ARCHIVE_SHA256 or source_commit!=TCI_COMMIT:
        raise RuntimeError('Reviewed Mac TCI archive/source changed; audit before benchmarking')
    if '#define CONFIG_TCG_INTERPRETER 1' not in (engine/'config-host.h').read_text():
        raise RuntimeError('TCI engine configuration changed')
    sources = [ROOT/'Tests/Fixtures/WebKitGuestCPU.c', ROOT/'Tests/Fixtures/WebKitGuestCPU.js',
               ROOT/'Tests/WebKitGuestCPUProbe.swift', Path(__file__).resolve()]
    report = dict(status='STARTED', scope='MAC original arithmetic workload; not GTA or Windows integration',
                  physicalIPhoneTested=False, gtaVTested=False, gameFilesChanged=False,
                  gameplayAppChanged=False, arbitraryX64Supported=False,
                  tciArchiveSHA256=archive_sha,tciSourceCommit=source_commit,
                  codeSHA256=hashlib.sha256(CODE).hexdigest(),
                  sources={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources})
    def save(): (out/'validation.json').write_text(json.dumps(report, indent=2)+'\n')
    save()
    try:
        with (out/'build.log').open('w') as log:
            subprocess.run(['xcrun','clang','-target','x86_64-apple-macos14.8','-O2','-Wall','-Wextra','-Werror',
                '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
                str(sources[0]),str(engine/'libunicorn.a'),'-lpthread','-o',str(out/'tci-loop')],
                stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
            subprocess.run(['xcrun','swiftc','-target','x86_64-apple-macos14.8',
                '-module-cache-path',str(out/'ModuleCache'),'-parse-as-library','-O',str(sources[2]),
                '-framework','AppKit','-framework','WebKit','-o',str(out/'webkit-loop')],
                stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        native = subprocess.run([str(out/'tci-loop')],capture_output=True,text=True,check=True,timeout=40)
        tci = json.loads(native.stdout)
        qualify_cases(tci.get('cases'))
        (out/'tci-result.json').write_text(json.dumps(tci,indent=2)+'\n')
        cases = [dict(seed=c['seed'],iterations=c['iterations'],expected=expected(c['seed'],c['iterations'])) for c in tci['cases']]
        payload = json.dumps(dict(code=list(CODE),cases=cases))
        (out/'index.html').write_text('<!doctype html><meta charset="utf-8"><script>const PCG_INPUT='+payload+';</script><script src="/probe.js"></script>')
        (out/'probe.js').write_bytes(sources[1].read_bytes())
        (out/'worker.js').write_text('onmessage=e=>{const a=new Int32Array(e.data.buffer);Atomics.store(a,0,43);postMessage(Atomics.load(a,0));};')
        class Handler(SimpleHTTPRequestHandler):
            def __init__(self,*a,**kw): super().__init__(*a,directory=str(out),**kw)
            def log_message(self,*a): pass
            def end_headers(self):
                self.send_header('Cross-Origin-Opener-Policy','same-origin')
                self.send_header('Cross-Origin-Embedder-Policy','require-corp')
                self.send_header('Cross-Origin-Resource-Policy','same-origin')
                self.send_header('Cache-Control','no-store')
                super().end_headers()
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            browser=subprocess.run([str(out/'webkit-loop'),f'http://127.0.0.1:{server.server_port}/index.html',str(out/'webkit-result.json')],
                capture_output=True,text=True,timeout=40)
            (out/'webkit-execution.log').write_text(browser.stdout+browser.stderr)
            browser.check_returncode()
        finally: server.shutdown();server.server_close();thread.join(timeout=3)
        webkit=json.loads((out/'webkit-result.json').read_text())
        qualify_cases(webkit.get('cases'),browser=True)
        if webkit.get('passed') is not True or webkit.get('rejectedUnsupportedPrograms')!=27:
            raise RuntimeError('Browser correctness or unsupported-program rejection failed')
        report.update(status='HOST_PROBE_PASSED' if webkit.get('passed') else 'HOST_PROBE_FAILED',
                      tci=tci,webkit=webkit,
                      comparison=[dict(iterations=a['iterations'],tciMs=a['executionMs'],
                          wasmMs=b['executionMs'],tciWarmMeanMs=a['warmMeanMs'],
                          wasmWarmMeanMs=b['warmMeanMs'],nativeMs=a.get('nativeMs')) for a,b in zip(tci['cases'],webkit['cases'])])
        save()
        print(json.dumps({k:report[k] for k in ('status','physicalIPhoneTested','gtaVTested','comparison')},indent=2))
        if not webkit.get('passed'): raise RuntimeError(webkit.get('error','Browser correctness checks failed'))
    except Exception as error:
        report.update(status='HOST_PROBE_FAILED',error=str(error));save();raise


if __name__=='__main__': main()
