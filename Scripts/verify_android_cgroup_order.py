#!/usr/bin/env python3
"""Boot a bounded real-kernel cgroup ordering regression on the Mac.

Uses the previously pinned Mac UTM runner, not an iPhone performance claim.
No Android/game disk is attached. All sources and exact kernel are sealed.
"""
import argparse, hashlib, json, subprocess, time
from pathlib import Path
from build_android_system_probe_ios import ROOT, archive_entry, sha

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();b=a.base.resolve();out=a.output.resolve();out.mkdir(exist_ok=False)
    sources=['Tests/Fixtures/AndroidCgroupCheck.c','Tests/Fixtures/AndroidCgroupInit.sh',
             'Tests/Fixtures/AndroidCgroupSetup.sh','Scripts/verify_android_cgroup_order.py']
    seals={s:sha(ROOT/s) for s in sources}
    for s in sources:
        t=out/'source-snapshot'/s;t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes((ROOT/s).read_bytes())
    clang=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/clang-22'
    subprocess.run([str(clang),'--target=aarch64-linux-gnu','-O2','-std=c11','-Wall','-Wextra','-Werror',
                    '-ffreestanding','-fno-builtin','-fno-stack-protector','-c',str(ROOT/sources[0]),'-o',str(out/'guest.o')],check=True)
    subprocess.run([str(clang.parent/'lld'),'-flavor','gnu','-m','aarch64elf','-static','-e','_start',str(out/'guest.o'),'-o',str(out/'guest.elf')],check=True)
    raw=(b/'ios-android-v33/AndroidSystem.app/initramfs.cpio').read_bytes();pos=0;bb=None
    while pos<len(raw):
        h=raw[pos:pos+110]
        if h[:6]!=b'070701':raise RuntimeError('Expected generated newc archive')
        v=[int(h[6+8*i:14+8*i],16) for i in range(13)]
        n=raw[pos+110:pos+110+v[11]-1].decode();s=(pos+110+v[11]+3)&~3
        if n=='bin/busybox':bb=raw[s:s+v[6]]
        pos=(s+v[6]+3)&~3
        if n=='TRAILER!!!':break
    if bb is None or hashlib.sha256(bb).hexdigest()!='a6bb1e6e349cbdfa690a78cd0017413c5446bdae02ee003ceb682d4ae1a004ff':raise RuntimeError('Pinned BusyBox required')
    cpio=b''
    for i,n in enumerate(['bin','dev','proc','sys']):cpio+=archive_entry(n,0o40755,ino=i+1)
    for i,(n,data) in enumerate([('init',(ROOT/sources[1]).read_bytes()),('hallow-cgroups.sh',(ROOT/sources[2]).read_bytes()),('hallow-cgroup-check',(out/'guest.elf').read_bytes()),('bin/busybox',bb)]):
        cpio+=archive_entry(n,0o100755,data,ino=i+8)
    cpio+=archive_entry('TRAILER!!!',0,ino=20);(out/'initramfs.cpio').write_bytes(cpio)
    kernel=b/'ubuntu-kernel-5.15/kernel.Image'
    if sha(kernel)!='46618648b9028844a92d4a62c095c6c9bc9eb008b2feb80d9de80a02b9118081':raise RuntimeError('Pinned kernel required')
    args=[str(b/'host-android-comparison/runner'),'/tmp/hallow-utm-host/UTM.app/Contents/Frameworks/qemu-aarch64-softmmu.framework/qemu-aarch64-softmmu',
          str(out/'console.log'),'qemu-system-aarch64','-nodefaults','-no-user-config','-machine','virt,gic-version=2','-cpu','cortex-a53',
          '-accel','tcg,thread=single,tb-size=16','-smp','1','-m','256','-display','none','-monitor','none',
          '-serial','file:'+str(out/'serial.log'),'-kernel',str(kernel),'-initrd',str(out/'initramfs.cpio'),
          '-append','console=ttyAMA0 rdinit=/init panic=-1 nokaslr enforcing=0 lsm=landlock,yama,bpf','-no-reboot']
    start=time.monotonic()
    with (out/'runner-out.log').open('w') as o,(out/'runner-err.log').open('w') as e:r=subprocess.run(args,stdout=o,stderr=e,timeout=35)
    s=(out/'serial.log').read_text(errors='replace')
    passed=r.returncode==0 and 'HALLOW_CGROUP_ORDER_FIX_PASS' in s and 'HALLOW_CGROUP_CHECK_FAIL' not in s
    if any(sha(ROOT/n)!=v for n,v in seals.items()):raise RuntimeError('Source changed during verification')
    report={'scope':'Real Linux on Mac, not iPhone performance proof','passed':passed,'returnCode':r.returncode,
            'elapsedSeconds':time.monotonic()-start,'arguments':args,'sourceSHA256':seals,'kernelSHA256':sha(kernel),
            'lines':[l for l in s.splitlines() if 'HALLOW_' in l]}
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ['arguments','sourceSHA256']}))
    if not passed:raise SystemExit(1)

if __name__=='__main__':main()
