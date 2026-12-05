#!/usr/bin/env python3
"""Select a dependency-ordered Android driver set from pinned Ubuntu packages."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import subprocess
import tarfile

VERSION = '5.15.0-198-generic'
PACKAGES = {
    'linux-modules': 'f33ac57fde28d3bc3395a3f6aac16f186299ad145a400333ee9ea0b130120ea3',
    'linux-modules-extra': '659b220ea7c6d897f59a5465bd56886f3d623bb4d37190ad5fe0b7667c9e20aa',
}
# These are needed by the actual netd startup path, plus the VM's clock,
# filesystem and Binder devices. This does not attach an external network.
REQUIRED = ('virtio_blk', 'binder_linux', 'rtc_pl031', 'dummy', 'xfrm_user',
            'nfnetlink_log', 'iptable_filter', 'iptable_raw', 'iptable_mangle',
            'iptable_nat', 'ip6table_filter', 'ip6table_raw', 'ip6table_mangle',
            'ip6table_nat', 'xt_mark', 'xt_owner', 'xt_bpf', 'xt_policy',
            'ipt_REJECT', 'ip6t_REJECT', 'xt_conntrack', 'xt_connmark',
            'xt_comment', 'xt_quota', 'xt_addrtype', 'xt_MASQUERADE',
            'xt_IDLETIMER', 'xt_tcpudp', 'xt_limit')
GRAPHICS_REQUIRED = ('virtio_blk', 'virtio_gpu')
SHARING_REQUIRED = ('9p', '9pnet_virtio')
NETWORK_STATS_REQUIRED = ('af_key',)

def profile(graphics=False,sharing=False,network_stats=False):
    if sum(map(bool,[graphics,sharing,network_stats]))>1:raise ValueError('Select one module profile')
    return ((NETWORK_STATS_REQUIRED,'android-network-stats-modules') if network_stats else
            (SHARING_REQUIRED,'android-sharing-modules') if sharing else
            (GRAPHICS_REQUIRED,'android-graphics-modules') if graphics else
            (REQUIRED,'android-modules'))

def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def modinfo(data):
    if data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<H', data, 18)[0] != 183:
        raise ValueError('Little-endian ARM64 ELF module required')
    offset = struct.unpack_from('<Q', data, 40)[0]
    size, count, names_index = struct.unpack_from('<HHH', data, 58)
    sections = [struct.unpack_from('<IIQQQQIIQQ', data, offset+i*size) for i in range(count)]
    names = sections[names_index]
    table = data[names[4]:names[4]+names[5]]
    for section in sections:
        if table[section[0]:].split(b'\0', 1)[0] == b'.modinfo':
            return dict(v.decode().split('=', 1) for v in
                        data[section[4]:section[4]+section[5]].split(b'\0') if b'=' in v)
    raise ValueError('Module metadata missing')

def payload(deb, output):
    """Extract the compressed tar member without depending on ar name truncation."""
    with deb.open('rb') as source:
        if source.read(8) != b'!<arch>\n':
            raise ValueError('Debian ar archive required')
        while header := source.read(60):
            size = int(header[48:58]); name = header[:16].strip().rstrip(b'/')
            if name == b'data.tar.zst':
                with output.open('wb') as target:
                    remaining = size
                    while remaining:
                        chunk = source.read(min(1024*1024, remaining))
                        if not chunk: raise ValueError('Truncated archive')
                        target.write(chunk); remaining -= len(chunk)
                return
            source.seek(size + size % 2, 1)
    raise ValueError('Expected package data.tar.zst')

def modules(archive):
    proc = subprocess.Popen(['zstd', '-dc', str(archive)], stdout=subprocess.PIPE)
    try:
        with tarfile.open(fileobj=proc.stdout, mode='r|') as tar:
            for entry in tar:
                if not entry.name.endswith('.ko'): continue
                path = PurePosixPath(entry.name)
                if path.is_absolute() or '..' in path.parts or not entry.isfile():
                    raise ValueError('Unsafe module entry')
                yield entry.name, tar.extractfile(entry).read()
        if proc.wait() != 0: raise ValueError('Package decompression failed')
    finally:
        proc.stdout.close()
        if proc.poll() is None: proc.terminate(); proc.wait()

def prepare(bundle,graphics=False,sharing=False,network_stats=False):
    required,directory = profile(graphics,sharing,network_stats)
    out = bundle/directory
    out.mkdir(exist_ok=True)
    archives = []
    for prefix, expected in PACKAGES.items():
        deb = bundle/f'{prefix}-{VERSION}_5.15.0-198.208_arm64.deb'
        if digest(deb) != expected: raise ValueError('Unqualified Ubuntu package: '+str(deb))
        archive = out/(prefix+'.tar.zst')
        payload(deb, archive); archives.append(archive)
    index = {}
    for archive in archives:
        for member, data in modules(archive):
            info = modinfo(data); name = info['name'].replace('-', '_')
            if not info['vermagic'].startswith(VERSION+' '): raise ValueError('Kernel version mismatch')
            if name in index: raise ValueError('Duplicate module '+name)
            index[name] = {'archive': archive.name, 'member': member,
                           'depends': info['depends'].split(',') if info['depends'] else [],
                           'sha256': hashlib.sha256(data).hexdigest(), 'filename':Path(member).name}
    builtin_file = bundle/'extracted-modules/lib/modules'/VERSION/'modules.builtin'
    builtins = {Path(p).stem.replace('-', '_') for p in builtin_file.read_text().splitlines()}
    ordered, visiting = [], set()
    def visit(name):
        if name in builtins or name in ordered: return
        if name in visiting: raise ValueError('Dependency cycle '+name)
        if name not in index: raise ValueError('Missing module dependency '+name)
        visiting.add(name)
        for dep in index[name]['depends']: visit(dep.replace('-', '_'))
        visiting.remove(name); ordered.append(name)
    for name in required: visit(name)
    selected = set(ordered)
    for archive in archives:
        for member, data in modules(archive):
            name = Path(member).stem.replace('-', '_')
            if name in selected:
                (out/index[name]['filename']).write_bytes(data)
    manifest = {'version':1, 'kernelVersion':VERSION, 'packageSHA256':PACKAGES,
                'required':list(required), 'builtins':sorted(builtins),
                'modules':[dict(name=name, **index[name]) for name in ordered]}
    (out/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    for archive in archives: archive.unlink()
    return load(bundle,graphics,sharing,network_stats)

def load(bundle,graphics=False,sharing=False,network_stats=False):
    required,directory = profile(graphics,sharing,network_stats)
    out = bundle/directory
    manifest = json.loads((out/'manifest.json').read_text())
    if (manifest['version'] != 1 or manifest['kernelVersion'] != VERSION or
        manifest['packageSHA256'] != PACKAGES or tuple(manifest['required']) != required):
        raise ValueError('Unqualified module manifest')
    seen = set(manifest['builtins']); plan = {}
    for module in manifest['modules']:
        name, filename = module['name'], module['filename']
        if Path(filename).name != filename or Path(filename).stem.replace('-', '_') != name:
            raise ValueError('Invalid module filename')
        if name in seen or not all(dep.replace('-', '_') in seen for dep in module['depends']):
            raise ValueError('Invalid module dependency order')
        path = out/filename
        if digest(path) != module['sha256']: raise ValueError('Changed module '+name)
        info = modinfo(path.read_bytes())
        if (info['name'].replace('-', '_') != name or
            not info['vermagic'].startswith(VERSION+' ') or
            info['depends'] != ','.join(module['depends'])):
            raise ValueError('Changed module metadata')
        seen.add(name); plan[filename] = path
    if not set(required) <= seen: raise ValueError('Incomplete Android kernel driver set')
    return plan

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('--graphics',action='store_true',help='Separate matched virtio-GPU/DRM closure')
    parser.add_argument('--sharing',action='store_true',help='Separate matched local 9p filesystem closure')
    parser.add_argument('--network-stats',action='store_true',help='PF_KEY socket used by Android network statistics RCU synchronization')
    args = parser.parse_args()
    plan = prepare(args.bundle,args.graphics,args.sharing,args.network_stats)
    print(json.dumps({'modules':len(plan), 'bytes':sum(p.stat().st_size for p in plan.values()),
                      'plan':list(plan)}))
