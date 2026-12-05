#!/usr/bin/env python3
"""Owned arithmetic/reference/rejection proof for the offline CEMS adapter."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import platform
from pathlib import Path
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
import cems_shader_baker as baker
from prepare_jsnow_cems_shader import prepare


def fixture():
    def inst(op, *args): return [((len(args) + 1) << 16) | op, *args]
    words = [0x07230203, 0x00010000, 0, 32, 0]
    def add(op, *args): words.extend(inst(op, *args))
    add(17, 1); add(14, 0, 1); add(15, 4, 20, 0x6e69616d, 0, 8, 9); add(16, 20, 7)
    add(71, 8, 30, 0); add(71, 9, 30, 0)
    add(19, 1); add(22, 2, 32); add(23, 3, 2, 4); add(32, 4, 1, 3); add(32, 5, 3, 3); add(33, 6, 1)
    add(43, 2, 10, 0x3f000000); add(43, 2, 11, 0x3e800000)
    add(44, 3, 12, 10, 10, 10, 10); add(44, 3, 13, 11, 11, 11, 11)
    add(59, 4, 8, 1); add(59, 5, 9, 3)
    add(54, 1, 20, 0, 6); add(248, 21); add(61, 3, 22, 8)
    add(133, 3, 23, 22, 12); add(83, 3, 24, 23); add(129, 3, 25, 24, 13)
    add(127, 3, 26, 25); add(131, 3, 27, 26, 13); add(62, 9, 27); add(253); add(56)
    return words


def reference(entry):
    return '''#include "kernel.h"
#include <cmath>
#include <cstdint>
#include <cstring>
#include <iostream>
int main(){
  float input[32], output[32], saved[32]; unsigned checks=0;
  for(unsigned seed=0;seed<64;++seed) for(unsigned mask=0;mask<256;++mask){
    for(unsigned c=0;c<4;++c)for(unsigned lane=0;lane<8;++lane){
      unsigned k=c*8+lane;input[k]=(int(seed*17+c*7+lane)%127-63)*0.125f;
      output[k]=saved[k]=1000.0f+float(k);
    }
    if(ENTRY(input,32,output,32,mask))return 1;
    for(unsigned k=0;k<32;++k){
      float a=input[k]*0.5f,b=a+0.25f,c=-b,expected=c-0.25f;
      if(!(mask>>(k%8)&1))expected=saved[k];
      uint32_t x,y;std::memcpy(&x,output+k,4);std::memcpy(&y,&expected,4);
      if(x!=y){std::cerr<<seed<<":"<<mask<<":"<<k;return 2;}
      ++checks;
    }
  }
  std::memcpy(saved,output,sizeof saved);
  if(ENTRY(nullptr,32,output,32,255)!=1 || ENTRY(input,31,output,32,255)!=1 ||
     ENTRY(input,32,output,31,255)!=1 || ENTRY(input,32,output,32,256)!=1 ||
     ENTRY(input,32,nullptr,32,255)!=1 || std::memcmp(saved,output,sizeof saved))return 3;
  float alias[32];std::memcpy(alias,input,sizeof alias);
  if(ENTRY(alias,32,alias,32,255))return 4;
  for(unsigned k=0;k<32;++k){float a=input[k]*0.5f,b=a+0.25f,c=-b;
    if(alias[k]!=c-0.25f)return 5;}
  std::cout<<"{\\"scalarReferenceComparisons\\":"<<checks<<",\\"invalidCallsRejected\\":5,\\"aliasChecked\\":true}\\n";
}
'''.replace('ENTRY', entry)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if out.exists(): raise ValueError('Fresh proof output required')
    out.mkdir(parents=True)
    proof = dict(schema='jsnow.cems-offline-shader-proof/1', status='INCOMPLETE',
        startedUTC=datetime.now(timezone.utc).isoformat(), rejectedControls=[], runs=[],
        originalGameExecuted=False, phoneUsed=False, performanceQualified=False,
        signedIOSDeliveryQualified=False, gameReady=False)
    words = fixture()
    def raw(w): return struct.pack('<' + 'I' * len(w), *w)
    def rejects(name, data):
        try: baker.validate(data)
        except ValueError: proof['rejectedControls'].append(name)
        else: raise AssertionError('Accepted: ' + name)
    try:
        data = raw(words); module = baker.validate(data)
        for n in range(20): rejects('header-truncated-' + str(n), data[:n])
        rejects('oversized', bytes(4 * (baker.MAX_WORDS + 1)))
        rejects('trailing-byte', data + b'\0')
        for index, value in ((0, 0), (1, 0x00010600), (3, 0), (3, 257), (4, 1)):
            changed = words.copy(); changed[index] = value
            rejects('header-' + str(index) + '-' + str(value), raw(changed))
        for op, wc, at in module['instructions']:
            rejects('zero-word-count-at-' + str(at), raw(words[:at] + [op] + words[at+1:]))
            rejects('unknown-opcode-at-' + str(at), raw(words[:at] + [(wc << 16) | 65535] + words[at+1:]))
        def mutation(name, op, delta, value):
            at = next(at for opcode, _, at in module['instructions'] if opcode == op)
            w = words.copy(); w[at + delta] = value; rejects(name, raw(w))
        mutation('compute-entry', 15, 1, 5); mutation('different-entry-name', 15, 3, 0)
        mutation('extra-capability', 17, 1, 2); mutation('unbound-interface', 15, 5, 7)
        mutation('64-bit-float', 22, 2, 64); mutation('wrong-vector-size', 23, 3, 3)
        mutation('uniform-pointer', 32, 2, 2); mutation('wrong-load-storage', 61, 3, 9)
        mutation('out-of-bound-result', 133, 2, 256); mutation('undefined-value', 129, 3, 31)
        mutation('scalar-arithmetic-operand', 133, 4, 10); mutation('input-store', 62, 1, 8)
        mutation('duplicate-id', 133, 2, 22); mutation('wrong-store-type', 62, 2, 10)
        rejects('missing-function-end', raw(words[:-1]))
        rejects('instructions-after-end', raw(words + [(1 << 16) | 253]))
        path = out / 'owned.spv'; path.write_bytes(data)
        built = prepare(path, out / 'prepared', compile_ios=True)
        (out / 'reference.cpp').write_text(reference(built['entry']))
        lane = ROOT / 'Reports/local/wine-pipeline.log'
        with lane.open('a') as f: f.write('\nJSNOW CEMS KERNEL PROOF sole sequential clang lane ' + out.name + '\n')
        try:
            vector = ['-mavx2', '-mfma'] if platform.machine() == 'x86_64' else []
            for name, flags in (('simd-asan-o1', [*vector, '-O1', '-fsanitize=address,undefined', '-fno-omit-frame-pointer']),
                                ('simd-o3', [*vector, '-O3']),
                                ('scalar-o3', ['-O3', '-DJSNOW_FORCE_SCALAR=1'])):
                command = ['xcrun', 'clang++', '-std=c++17', '-ffp-contract=off', '-Wall', '-Wextra', '-Werror',
                    *flags, '-I', str(baker.UPSTREAM / 'icd'), '-I', str(baker.UPSTREAM / 'src'),
                    '-I', str(out / 'prepared'), str(out / 'prepared/kernel.cpp'), str(out / 'reference.cpp'),
                    '-o', str(out / name)]
                with (out / (name + '.build.stdout')).open('w') as so, (out / (name + '.build.stderr')).open('w') as se:
                    subprocess.run(command, stdout=so, stderr=se, check=True, timeout=90)
                with (out / (name + '.stdout')).open('w') as so, (out / (name + '.stderr')).open('w') as se:
                    subprocess.run([str(out / name)], stdout=so, stderr=se, check=True, timeout=60)
                proof['runs'].append(dict(name=name, command=command,
                    results=json.loads((out / (name + '.stdout')).read_text())))
        finally:
            with lane.open('a') as f: f.write('JSNOW CEMS KERNEL PROOF lane released\n')
        proof['candidateReceiptSHA256'] = hashlib.sha256((out / 'prepared/receipt.json').read_bytes()).hexdigest()
        proof['arm64IOSArchiveCompiled'] = built.get('arm64IOSArchiveCompiled', False)
        proof['sourceSHA256'] = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (Path(__file__).resolve(), ROOT / 'Scripts/prepare_jsnow_cems_shader.py',
                      ROOT / 'jsnow/Bakery/cems_shader_baker.py')}
        proof['status'] = 'OWNED_STATIC_CEMS_ARITHMETIC_KERNEL_REFERENCE_AND_ARM64_COMPILE_CHECKED_NOT_GAMEPLAY'
    except BaseException as e:
        proof['failure'] = type(e).__name__ + ': ' + str(e); raise
    finally:
        proof['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'status': proof['status'], 'output': str(out), 'rejected':len(proof['rejectedControls'])}))


if __name__ == '__main__': main()
