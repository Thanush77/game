#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the actual DXMT draw marshallers and compile their iOS Metal library.

Host execution uses the source function bodies with Metal address-space and
entry-point attributes removed, plus a fixture watchdog. It is not a GPU run.
The independent oracle checks dispatch arithmetic, batch advancement and an
early terminator. The saved old source must fail the same checks.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DXMT = ROOT / 'ThirdParty/downloads/madeira/research/dxmt'
SOURCE = DXMT / 'src/dxmt/dxmt_command.metal'
PATCH = ROOT / 'ThirdParty/patches/dxmt-ios-local-d3d11.patch'

HARNESS = r'''
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <vector>
using uint = unsigned int;
using ushort = unsigned short;
using ulong = unsigned long;
static_assert(sizeof(uint)==4 && sizeof(ushort)==2 && sizeof(ulong)==8);
struct uint2 { uint x, y; };
static uint fixture_steps, fixture_limit;
/* ACTUAL_BODIES */
struct Input { uint vertices, instances; unsigned long cap; bool end; };
static unsigned checks;
static void check(bool ok) {
  ++checks;
  if (!ok) throw std::runtime_error("dispatch or terminator mismatch");
}
static void scenario(const std::vector<Input>& in, bool ts) {
  const uint sentinel = 0xdeadbeef;
  std::vector<uint2> draws;
  for (auto i : in) draws.push_back({i.vertices, i.instances});
  std::vector<DXMTDispatchArguments> out(in.size(), {sentinel, sentinel, sentinel});
  std::vector<DXMTGSDispatchMarshal> gs;
  std::vector<DXMTTSDispatchMarshal> tess;
  for (size_t i=0; i<in.size(); ++i) {
    gs.push_back({draws[i], out[i], in[i].cap, 32, uint(in[i].end)});
    tess.push_back({draws[i], out[i], in[i].cap, 3, 4, uint(in[i].end)});
  }
  fixture_steps=0; fixture_limit=uint(in.size());
  if (ts) ts_draw_arguments_marshal(tess.data());
  else gs_draw_arguments_marshal(gs.data());
  bool ended=false;
  for (size_t i=0; i<in.size(); ++i) {
    if (ended) {
      check(out[i].x==sentinel && out[i].y==sentinel && out[i].z==sentinel);
      continue;
    }
    // Independent wide-integer oracle; fixtures use valid positive divisors,
    // whole tessellation patches, and non-overflowing dispatch products.
    uint64_t units=ts ? in[i].vertices/3 : in[i].vertices;
    uint64_t divisor=ts ? 4 : 32;
    uint64_t groups=(units+divisor-1)/divisor;
    bool empty=in[i].vertices==0 || in[i].instances==0;
    bool excessive=groups*in[i].instances>in[i].cap;
    if (empty || excessive) check(out[i].x==0 && out[i].y==0 && out[i].z==0);
    else check(out[i].x==groups && out[i].y==in[i].instances && out[i].z==1);
    if (in[i].end) {
      check(fixture_steps==i+1);
      ended=true;
    }
  }
  check(ended);
}
int main() {
  try {
    for (bool ts : {false,true}) {
      scenario({{96,2,100,true}},ts);
      scenario({{96,2,100,false},{192,3,100,false},{288,1,100,true}},ts);
      scenario({{0,1,~0ul,true}},ts);
      scenario({{96,0,~0ul,true}},ts);
      scenario({{96,2,1,true}},ts);
      scenario({{96,2,100,true},{192,3,100,true}},ts);
      uint seed=12345;
      for (uint n=0;n<1024;++n) {
        std::vector<Input> in;
        for (uint i=0;i<4;++i) {
          seed=seed*1664525u+1013904223u;
          uint vertices=((seed>>8)%1001)*3;
          uint instances=(seed>>20)%20;
          in.push_back({vertices,instances,(seed>>3)%4096,i==3});
        }
        scenario(in,ts);
      }
    }
    std::printf("{\"checks\":%u,\"scenarios\":2060}\n",checks);
    return 0;
  } catch (const std::exception& e) {
    std::fprintf(stderr,"%s\n",e.what()); return 1;
  }
}
'''


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def harness(text):
    begin = text.index('struct DXMTDispatchArguments {')
    end = text.index('struct depth_stencil_out', begin)
    body = text[begin:end]
    assert body.count('for(;;) {') == 2
    for before, after in [('[[vertex]] ', ''), (' [[buffer(0)]]', ''),
                          ('constant ', ''), ('device ', '')]:
        body = body.replace(before, after)
    body = body.replace('for(;;) {', 'for(;;) { if (++fixture_steps>fixture_limit) throw std::runtime_error("batch did not terminate");')
    return HARNESS.replace('/* ACTUAL_BODIES */', body)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--before', required=True, type=Path)
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    busy = {'swiftc','swift-frontend','clang','clang++','xcodebuild','make','cmake','ld','metal'}
    if any(Path(v.strip()).name in busy for v in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise RuntimeError('Build lane occupied')
    pipeline = ROOT / 'Reports/local/wine-pipeline.log'
    receipt = {'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
               'phoneUsed':False,'liveTelegram':False,'gameExecuted':False,'gpuExecuted':False,
               'gameplayQualified':False,'fps120Qualified':False,'phone10PercentQualified':False,
               'fiveHourHeatQualified':False,'commands':[],
               'scope':'Actual marshaller host-body arithmetic/liveness and offline iOS Metal compilation; no GPU or game run'}
    inputs=[SOURCE,PATCH,Path(__file__).resolve(),a.before.resolve()]
    receipt['sourcesSHA256']={str(v.relative_to(ROOT)):sha(v) for v in inputs}
    def run(label,cmd,expected=0):
        cmd=list(map(str,cmd));receipt['commands'].append(cmd)
        r=subprocess.run(cmd,capture_output=True,timeout=90)
        (out/(label+'.stdout')).write_bytes(r.stdout);(out/(label+'.stderr')).write_bytes(r.stderr)
        if r.returncode!=expected:raise RuntimeError(label+' unexpected exit '+str(r.returncode))
        return r.stdout
    with pipeline.open('a') as log:log.write('\nJSNOW DXMT GS/TS sole shader/ASan lane '+out.name+'\n')
    try:
        assert subprocess.check_output(['git','-C',str(DXMT),'rev-parse','HEAD'],text=True).strip()=='ca8a2516d819e7e1f366981825ad1f0d26f80fdd'
        assert subprocess.check_output(['git','-C',str(DXMT),'diff','HEAD'])==PATCH.read_bytes()
        for name,text,expected in [('current',SOURCE.read_text(),0),('old-defect',a.before.read_text(),1)]:
            cpp=out/(name+'.cpp');cpp.write_text(harness(text))
            binary=out/name
            run(name+'-build',['xcrun','clang++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                              '-fsanitize=address,undefined',cpp,'-o',binary])
            stdout=run(name+'-run',[binary],expected)
            if expected==0:receipt['hostBodyChecks']=json.loads(stdout)
        assert 'batch did not terminate' in (out/'old-defect-run.stderr').read_text()
        receipt['savedOldBatchDefectDetected']=True
        # Detect the missing empty-draw guard separately, so an advancing loop
        # alone cannot satisfy the regression.
        current=SOURCE.read_text()
        empty_guard='if ((task.draw_arguments.x * task.draw_arguments.y) == 0 ||\n        x * task.draw_arguments.y > task.max_object_threadgroups) {'
        assert current.count(empty_guard)==2
        mutant=out/'missing-empty-guard.cpp'
        mutant.write_text(harness(current.replace(empty_guard,'if (x * task.draw_arguments.y > task.max_object_threadgroups) {')))
        run('empty-mutant-build',['xcrun','clang++','-std=c++17','-O1','-Wall','-Wextra','-Werror',
                                  '-fsanitize=address,undefined',mutant,'-o',out/'empty-mutant'])
        run('empty-mutant-run',[out/'empty-mutant'],1)
        assert 'dispatch or terminator mismatch' in (out/'empty-mutant-run.stderr').read_text()
        receipt['missingEmptyGuardDetected']=True
        (out/'dxmt_command.metal').write_bytes(SOURCE.read_bytes())
        run('metal-ios',['xcrun','-sdk','iphoneos','metal','-std=metal3.1','--target=air64-apple-ios18.0',
                         '-c',out/'dxmt_command.metal','-o',out/'dxmt_command.air'])
        run('metallib-ios',['xcrun','-sdk','iphoneos','metallib',out/'dxmt_command.air','-o',out/'dxmt_command.metallib'])
        assert all(sha(ROOT/v)==digest for v,digest in receipt['sourcesSHA256'].items())
        receipt['status']='DXMT_GSTS_HOST_BODY_AND_IOS_METAL_COMPILE_VERIFIED_NOT_GPU_GAMEPLAY'
    finally:
        receipt['artifactsSHA256']={str(v.relative_to(out)):sha(v) for v in out.rglob('*') if v.is_file() and v.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
        with pipeline.open('a') as log:log.write('JSNOW DXMT GS/TS DONE '+receipt['status']+'; lane released\n')
    print(receipt['status'])


if __name__=='__main__':
    main()
