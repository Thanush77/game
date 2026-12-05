#!/usr/bin/env python3
"""Stage existing, hash-pinned original PE fixtures and unchanged Wine clocks.

No game code, launcher, protection, or host executable-memory manipulation.
"""
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import unicodedata
from make_webkit_nt_file_fixture import fixture as file_fixture
from make_webkit_process_fixture import fixture as process_fixture, lifecycle_fixtures, heap_fixture
from make_webkit_thread_fixture import fixture as thread_fixture

ROOT = Path(__file__).resolve().parents[1]
NTDLL = Path('PCGameRuntime/Fixtures/jit-free-wine-process/ntdll.dll')
CLIENT = Path('PCGameRuntime/Fixtures/jit-free-clocks-x64.exe')
MEMORY = Path('PCGameRuntime/Fixtures/jit-free-wine-core/nt-memory-main.exe')
SYNC = Path('ThirdParty/downloads/madeira/wine/dlls/ntdll/unix/sync.c')
PRIVATE = SYNC.parent/'unix_private.h'
PROCESS_FIXTURES = {
    'modules.exe': Path('PCGameRuntime/Fixtures/jit-free-modules/module-main.exe'),
    'forward.dll': Path('PCGameRuntime/Fixtures/jit-free-modules/forward.dll'),
    'math.dll': Path('PCGameRuntime/Fixtures/jit-free-modules/math.dll'),
    'tls.exe': Path('PCGameRuntime/Fixtures/jit-free-tls-x64.exe'),
    'kernel32.dll': Path('PCGameRuntime/Fixtures/jit-free-wine-process/kernel32.dll'),
    'kernelbase.dll': Path('PCGameRuntime/Fixtures/jit-free-wine-process/kernelbase.dll'),
}
NLS_FIXTURES={name:Path('ThirdParty/downloads/madeira/app/Madeira/nls')/name
              for name in ['c_1252.nls','c_437.nls','l_intl.nls','locale.nls','sortdefault.nls','normnfc.nls','c_20127.nls']}
GRAPHICS_FIXTURES={name:Path('Reports/local/jit-free-shaders-20261005/fixtures/mac')/name
                  for name in ['ucrtbase.dll','winemetal.dll','metal-shader.exe']}
API_SET=Path('PCGameRuntime/Fixtures/jit-free-wine-d3d/apiset.bin')
GDI=Path('ThirdParty/build/wine-interpreter-x64/dlls/gdi32/x86_64-windows/gdi32.dll')
WIN32U=Path('ThirdParty/build/wine-interpreter-x64/dlls/win32u/x86_64-windows/win32u.dll')
USER_FIXTURES={name:Path('PCGameRuntime/Fixtures/jit-free-wine-d3d/windows/system32')/name
               for name in ['user32.dll','imm32.dll','advapi32.dll','sechost.dll','msvcrt.dll']}
SOURCES = [NTDLL, CLIENT, MEMORY, SYNC, PRIVATE, Path('Scripts/make_webkit_nt_file_fixture.py'),
           Path('Scripts/make_jit_free_module_fixtures.py'), Path('Scripts/make_webkit_process_fixture.py'), Path('Scripts/make_webkit_thread_fixture.py'),
           *PROCESS_FIXTURES.values(), *NLS_FIXTURES.values(), *GRAPHICS_FIXTURES.values(), *USER_FIXTURES.values(), API_SET,GDI,WIN32U,Path('ThirdParty/downloads/madeira/wine/tools/make_unicode'),
           Path(__file__).resolve().relative_to(ROOT)]
PINNED = {'ntdll.dll': '2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b',
          'win32u.dll':'9bf8766f683ed0740befb9631862f6ac53fa042cd3c47c439555458351d42d6c',
          'user32.dll':'16f4fab364480fb43575a345bc9457ba84307ddc289482241e89f26d87dd1470',
          'imm32.dll':'11c42ef7026b1e4b8a3f4313d30d5237f1550c74bba5152747ebfa39b9a5c625',
          'advapi32.dll':'0cf25436a55f37bd6253ab1cc6ca5df532fae462bc392024ac8fa97a1ead4045',
          'sechost.dll':'5375e281215f7b81cfc793e6d8f920b354f790c9b363a89e29e359b580810f05',
          'msvcrt.dll':'14557cf529c85de0833df6fac048a6824ae1d07fb2108f70f34ec4c525244eae',
          'clocks.exe': '8f7c897706c68ce346df02bfa82450cb428b68fcab30a56925214c597d450ed0',
          'memory.exe': '6d32e41a765f7f55c483aa93c01eaaddd6d5423da8127766f12738189dbdfcda',
          'modules.exe': '03e62f66e859d01a59691bfb1facc03c9b91d64d28fa2d43168d660f0b40c73e',
          'forward.dll': '5bbac5644e8c512a419b1d15c67f9485e0fc7ddef37c744f123e76238844ba65',
          'math.dll': 'c648fb0aa944787a7c2b05790789b41bdce3adba3cd64347bd0ee8e52e45adc5',
          'tls.exe': 'b34e1533acd883920ca5f89522cd1be6cdc5b5782335e4bad37fe4b58be34f61',
          'kernel32.dll': '9945c365c703447cc283dc35afe9ae16bec80d67862f1368c984282e664519b5',
          'kernelbase.dll': 'acb4bdc3f3c66c1649499d266aab0999feb90c19bc0b828287815d5bceebc129',
          'c_1252.nls':'e2634ee32da7977d762d2d45be2053309ee718572a7d8bb0034180dc1b0b6b76',
          'c_437.nls':'04d741575060dfcd57d8650f70e65db154944bae95e8dfbe058fadee639e21d0',
          'l_intl.nls':'ad190cb85aa387d3d92a9d97ff254e20bf982a2ea9c11c2cad651ba0f8d20584',
          'locale.nls':'868e5d3a3f115c2649706f566f9741aa3e2c6927c10b3f07d5e4c76b0e403115',
          'sortdefault.nls':'2e58e6165d423c8764af40ebd30a9567e4ca710e230f93817e36df7bed3fd433',
          'normnfc.nls':'d89888aee9e19d046d3d13aa5d385b81e86655285ce04cb7d4e6cb27132b7c0a',
          'c_20127.nls':'951a19ce0d3c785d12ea94cb28ce5c2c096d302e35b3fb3e8b35248a006435ba',
          'ucrtbase.dll':'045b3fb34e8293e40b9dc7dcd48c39cfebfb52345c0bb98239085fa97598aa52',
          'winemetal.dll':'57ad153bddba19a7afbcafb3ae0771db6266876fa72e9182c35d2873036cf2f1',
          'metal-shader.exe':'c4bf5505f7ae3f349772b7d451578ac26a4c2c07269980e61dc9a231822d2cfc',
          'apiset.bin':'bb69d005b4f071f78fe70e218591f8682ba4ea7ee659b1d3bf69acebdaf877b9',
          'gdi32.dll':'26ff29c6ed3481edf6d1ec4b9ed00366926dc0d716c0b262a5691607179fa26c'}


def function(source, name):
    match = re.search(r'^(?:static inline ULONGLONG|NTSTATUS WINAPI) '+name+r'\s*\(', source, re.M)
    if not match:
        raise RuntimeError('Wine source function missing: '+name)
    start = source.index('{', match.start()); depth = 0
    for i in range(start, len(source)):
        if source[i] == '{':
            depth += 1
        elif source[i] == '}':
            depth -= 1
            if depth == 0:
                return source[match.start():i+1]
    raise RuntimeError('Unterminated Wine function: '+name)


def stage(out):
    out.mkdir(parents=True, exist_ok=True)
    for name, source in [('ntdll.dll', NTDLL), ('clocks.exe', CLIENT), ('memory.exe', MEMORY), *PROCESS_FIXTURES.items(), *NLS_FIXTURES.items(),*GRAPHICS_FIXTURES.items(),*USER_FIXTURES.items(),('apiset.bin',API_SET),('gdi32.dll',GDI),('win32u.dll',WIN32U)]:
        digest = hashlib.sha256((ROOT/source).read_bytes()).hexdigest()
        if digest != PINNED[name]:
            raise RuntimeError('Windows component fixture changed: '+name)
        shutil.copyfile(ROOT/source, out/name)
    (out/'files.exe').write_bytes(file_fixture())
    (out/'create-files.exe').write_bytes(file_fixture(create=True))
    (out/'process.exe').write_bytes(process_fixture())
    (out/'heap.exe').write_bytes(heap_fixture())
    thread_fixtures={'threads.exe':thread_fixture(callbacks=True),'suspended.exe':thread_fixture(suspended=True,callbacks=True),
                     'exit-thread.exe':thread_fixture(explicit_exit=True,callbacks=True),'deadlock.exe':thread_fixture(deadlock=True,callbacks=True),
                     'rtl-threads.exe':thread_fixture(api='rtl',callbacks=True),'rtl-suspended.exe':thread_fixture(api='rtl',suspended=True,callbacks=True),
                     'win32-threads.exe':thread_fixture(api='win32',callbacks=True),'win32-suspended.exe':thread_fixture(api='win32',suspended=True,callbacks=True)}
    for name,binary in thread_fixtures.items():(out/name).write_bytes(binary)
    lifecycle=lifecycle_fixtures()
    for name,binary in lifecycle.items():(out/name).write_bytes(binary)
    # Independent Python codecs/UCD supply expectations, not Wine's table
    # bytes or the JS implementation. CP1252's undefined bytes use Windows'
    # identity control-code mappings. Unicode expansions are outside WCHAR
    # single-character casing; use only unchanged or one-code-point results.
    # l_intl.nls has non-linguistic, round-trip casing (Wine make_unicode's
    # remove_linguistic_mappings), not Python's linguistic upper/lower. Build
    # expectations independently from UCD with that documented rule, retaining
    # final sigma unchanged rather than changing the original table or engine.
    reference={'source':'Python standard codecs and Unicode character database',
               'unicodeVersion':unicodedata.unidata_version,'caseRule':'non-linguistic round-trip WCHAR casing',
               'codePages':{},'case':[]}
    for codec in ['cp1252','cp437']:
        points=[]
        for c in range(256):
            try:points.append(ord(bytes([c]).decode(codec)))
            except UnicodeDecodeError:points.append(c)
        reference['codePages'][codec]=points
    points=[0,9,32,255,256,4095,4096,0x20ac,0x4e2d,0xd800,0xdbff,0xdc00,0xdfff,0xfffd,0xffff,
            *range(65,91),*range(97,123),*range(0xc0,0x100),*range(0x391,0x3ca),*range(0x410,0x450)]
    for c in sorted(set(points)):
        upper,lower=chr(c).upper(),chr(c).lower()
        if len(upper)==1 and len(lower)==1:
            expected_upper=upper if upper.lower()==chr(c) else chr(c)
            expected_lower=lower if lower.upper()==chr(c) else chr(c)
            reference['case'].append({'input':c,'upper':ord(expected_upper),'lower':ord(expected_lower)})
    (out/'nls-reference.json').write_text(json.dumps(reference)+'\n')
    # Independent Python decoding supplies the original namespace's names and
    # host aliases. JS must agree with these bytes and Wine's real query code.
    schema=(ROOT/API_SET).read_bytes()
    _,size,_,count,entries,_,_=struct.unpack_from('<7I',schema)
    def wide(offset,length):
        if offset>size or length>size-offset:raise RuntimeError('API-set reference span')
        return schema[offset:offset+length].decode('utf-16le')
    contracts=[]
    for i in range(count):
        _,name,length,_,values,value_count=struct.unpack_from('<6I',schema,entries+i*24)
        targets=[]
        for j in range(value_count):
            _,alias,alias_length,target,target_length=struct.unpack_from('<5I',schema,values+j*20)
            targets.append(dict(alias=wide(alias,alias_length),target=wide(target,target_length) if target else None))
        contracts.append(dict(name=wide(name,length),targets=targets))
    (out/'apiset-reference.json').write_text(json.dumps(dict(source='Independent Python struct/UTF-16 decoding of pinned original Wine schema',contracts=contracts))+'\n')
    sync, private = (ROOT/SYNC).read_text(), (ROOT/PRIVATE).read_text()
    excerpts = {name: function(source, name) for source, name in [
        (private, 'ticks_from_time_t'), (sync, 'monotonic_counter'),
        (sync, 'NtQueryPerformanceCounter'), (sync, 'NtQuerySystemTime')]}
    prelude = '''// LGPL-2.1-or-later; unchanged bodies from pinned Wine sync.c/unix_private.h.
#include <stdint.h>
#include <sys/time.h>
#include <time.h>
#include <mach/mach_time.h>
typedef uint64_t ULONGLONG;
typedef uint32_t ULONG;
typedef int32_t NTSTATUS;
typedef union { int64_t QuadPart; } LARGE_INTEGER;
#define WINAPI
#define STATUS_SUCCESS 0
#define HAVE_CLOCK_GETTIME 1
#define TICKSPERSEC 10000000
#define SECS_1601_TO_1970 ((369 * 365 + 89) * (ULONGLONG)86400)
static ULONGLONG server_start_time;
volatile long long ios_qpc_syscalls;
'''
    (out/'wine-clock.c').write_text(prelude+'\n\n'.join(excerpts.values())+'\n')
    report = dict(scope='Original PEs + unmodified Wine export wrappers + native clocks and read-only file adapter',
                  fixtures={**PINNED, 'files.exe': hashlib.sha256((out/'files.exe').read_bytes()).hexdigest(),
                            'create-files.exe':hashlib.sha256((out/'create-files.exe').read_bytes()).hexdigest(),
                            'process.exe': hashlib.sha256((out/'process.exe').read_bytes()).hexdigest(),
                            'heap.exe': hashlib.sha256((out/'heap.exe').read_bytes()).hexdigest(),
                            'nls-reference.json': hashlib.sha256((out/'nls-reference.json').read_bytes()).hexdigest(),
                            'apiset-reference.json': hashlib.sha256((out/'apiset-reference.json').read_bytes()).hexdigest(),
                            **{name:hashlib.sha256(binary).hexdigest() for name,binary in thread_fixtures.items()},
                            **{name:hashlib.sha256(binary).hexdigest() for name,binary in lifecycle.items()}},
                  fullWindowsLoader=False, graphicsIntegrated=False, gtaVTested=False,
                  clockBodies={name: hashlib.sha256(body.encode()).hexdigest() for name, body in excerpts.items()},
                  clockSourceSHA256=hashlib.sha256((out/'wine-clock.c').read_bytes()).hexdigest())
    (out/'windows-fixtures.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    print(json.dumps(stage(parser.parse_args().output.resolve()), indent=2))
