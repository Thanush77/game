#!/usr/bin/env python3
"""Apply bounded compatibility overlays to a verified phase-0 core build."""
import argparse
from datetime import datetime,timezone
import hashlib,json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('base-build','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();base=a.base_build.resolve();old=json.loads((base/'receipt.json').read_text())
    if old['status']!='PHASE0_NATIVE_SOURCE_CORE_BUILT_NOT_GAMEPLAY':raise ValueError('Base core required')
    for n,h in old['sourceSHA256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Base input changed: '+n)
    if sha(base/'libjsnow_phase0.a')!=old['librarySHA256']:raise ValueError('Base archive changed')
    active=subprocess.check_output(['ps','-Ao','comm'],text=True).splitlines()
    if any(Path(n.strip()).name in {'make','cmake','clang','clang++','swiftc','swift-frontend','xcodebuild','ld'} for n in active):raise ValueError('Build lane occupied')
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);overlay=out/'overlays';overlay.mkdir();objects=out/'objects';objects.mkdir()
    source=ROOT/'ThirdParty/downloads/jsnow-phase0-tyrquake'/('tyrquake-'+old['revision'])
    record={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
            'target':old['target'],'revision':old['revision'],'sourceSHA256':dict(old['sourceSHA256']),
            'baseReceiptSHA256':sha(base/'receipt.json'),'commands':[],
            'phoneUsed':False,'gameExecuted':False,'phase0Complete':False}
    for path in (Path(__file__).resolve(),ROOT/'jsnow/Phase0/ColorMap.h',ROOT/'jsnow/Phase0/SurfaceBounds.h',ROOT/'jsnow/Phase0/Visibility.h'):
        record['sourceSHA256'][str(path.relative_to(ROOT))]=sha(path)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW PHASE0 OVERLAY sole sequential lane '+out.name+'\n')
    def run(cmd,label,cwd=ROOT):
        cmd=list(map(str,cmd));record['commands'].append(cmd)
        with (out/(label+'.stdout')).open('w') as so,(out/(label+'.stderr')).open('w') as se:
            subprocess.run(cmd,cwd=cwd,stdout=so,stderr=se,timeout=120,check=True)
    try:
        run(['xcrun','ar','-x',base/'libjsnow_phase0.a'],'extract',objects)
        host=(source/'common/host.c').read_text()
        before='if (com_filesize != 16385) {'
        if host.count(before)!=1:raise ValueError('Pinned colormap guard mismatch')
        host='#include "ColorMap.h"\n'+host.replace(before,'if (!jn_colormap_cutoff(host_colormap, (size_t)com_filesize, &host_fullbrights)) {')
        host=host.replace('expected 16385','expected 16384 or 16385')
        before='host_fullbrights = 256 - host_colormap[16384];'
        if host.count(before)!=1:raise ValueError('Pinned colormap assignment mismatch')
        host=host.replace(before,'/* host_fullbrights was validated/derived above without altering the lookup table. */')
        libretro=(source/'common/libretro.c').read_text()
        before='vid.fullbright = 256 - LittleLong(*((int *)vid.colormap + 2048));'
        if libretro.count(before)!=1:raise ValueError('Pinned fullbright read mismatch')
        libretro=libretro.replace(before,'extern int host_fullbrights;\n    vid.fullbright = host_fullbrights;')
        model=(source/'common/model.c').read_text()
        before='if (s->extents[i] < 0 || s->extents[i] > 256)'
        if model.count(before)!=1:raise ValueError('Pinned extent guard mismatch')
        model='#include "SurfaceBounds.h"\n#include "Visibility.h"\n'+model.replace(before,'if (!jn_surface_extent_valid(s->texinfo->texture->name, s->extents[i]))')
        before='if (p == -1)\n         out->compressed_vis = NULL;'
        if model.count(before)!=2:raise ValueError('Pinned visibility guards mismatch')
        model=model.replace(before,'if (jn_visibility_is_absent(p, loadmodel->visdatasize))\n         out->compressed_vis = NULL;')
        hostcmd='#define SKIP_STDIO_REDEFINES\n#include <streams/file_stream_transforms.h>\n'+(source/'common/host_cmd.c').read_text()
        before='if (c < 0x20 || c == 0x7f)'
        if hostcmd.count(before)!=1:raise ValueError('Pinned save comment writer mismatch')
        hostcmd=hostcmd.replace(before,'if (c <= 0x20 || c == 0x7f)')
        before='\n   rfscanf(f, "%32767s\\n", str);\n'
        if hostcmd.count(before)!=1:raise ValueError('Pinned save comment reader mismatch')
        hostcmd=hostcmd.replace(before,
            '\n   if (!rfgets(str, 32768, f) || !strchr(str, \'\\n\')) {\n'
            '      Con_Printf("Malformed save comment line\\n");\n'
            '      rfclose(f);\n      goto done;\n   }\n')
        for name,text in [('host.c',host),('libretro.c',libretro),('model.c',model),('host_cmd.c',hostcmd)]:
            unit=overlay/name;unit.write_text(text)
            # Reuse the exact upstream build command, with only this unit,
            # dependency output and two overlay include directories changed.
            matches=[c for c in old['commands'] if '-c' in c and Path(c[c.index('-c')+1]).name==name]
            if len(matches)!=1:raise ValueError('Base compilation command missing')
            cmd=matches[0].copy();member=Path(cmd[cmd.index('-o')+1]).name
            if not (objects/member).is_file():raise ValueError('Base archive member missing')
            cmd[cmd.index('-c')+1]=str(unit);cmd[cmd.index('-o')+1]=str(objects/member)
            cmd[cmd.index('-MF')+1]=str(overlay/(name+'.d'))
            cmd[2:2]=['-I'+str(source/'common'),'-I'+str(ROOT/'jsnow/Phase0')]
            run(cmd,name)
            record['sourceSHA256'][str(unit.relative_to(ROOT))]=sha(unit)
        library=out/'libjsnow_phase0.a';run(['xcrun','libtool','-static','-o',library,*sorted(objects.glob('*.o'))],'archive')
        record.update(status='PHASE0_NATIVE_SOURCE_CORE_BUILT_NOT_GAMEPLAY',library=str(library),librarySHA256=sha(library),
                      compatibilityOverlays=['complete-colormap-with-optional-trailer','shared-validated-fullbright-cutoff','actual-sky-water-surface-routing-bounds','empty-brush-model-visibility','bounded-save-comment-line-and-space-encoding'],
                      gameLogic='original-QuakeC-interpreter-baseline',unitCount=len(list(objects.glob('*.o'))))
    except BaseException as e:record['failure']=type(e).__name__+': '+str(e);raise
    finally:
        record['finishedUTC']=datetime.now(timezone.utc).isoformat();(out/'receipt.json').write_text(json.dumps(record,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW PHASE0 OVERLAY DONE '+record['status']+' lane released\n')
    print(json.dumps({'status':record['status'],'target':old['target'],'output':str(out)}))


if __name__=='__main__':main()
