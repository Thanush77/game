# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded SM4 RDEF/signature layout data for offline resource candidates.

Independent implementation, using Wine's reflection.c and Microsoft's public
descriptor definitions as layout references. No shader execution or game data
values are supplied. Unsupported type/layout variants stop explicitly.
"""
import struct
from rage_fxc import dxbc, require


def shader_layout(data, stage):
    require(stage in ('vertex', 'pixel'), 'layout-stage-profile')
    require(dxbc(data, 1 if stage == 'vertex' else 0) == (4, 0), 'layout-sm40-profile')
    chunks = {}
    for i in range(struct.unpack_from('<I',data,28)[0]):
        at = struct.unpack_from('<I',data,32+4*i)[0]
        kind,length = struct.unpack_from('<4sI',data,at)
        require(kind not in chunks, 'layout-duplicate-chunk')
        chunks[kind] = data[at+8:at+8+length]
    require(all(kind in chunks for kind in (b'RDEF',b'ISGN',b'OSGN')), 'layout-required-chunk')

    def region(raw, at, size):
        require(type(at) is int and 0 <= at <= len(raw) and 0 <= size <= len(raw)-at, 'layout-range')
        return raw[at:at+size]

    def words(raw, at, count): return struct.unpack('<'+'I'*count,region(raw,at,4*count))
    def name(raw, at):
        require(0 < at < len(raw), 'layout-name-offset')
        end = raw.find(b'\0',at,min(at+1025,len(raw)))
        require(end > at and all(32 <= b <= 126 for b in raw[at:end]), 'layout-name-encoding')
        return raw[at:end].decode('ascii')

    raw = chunks[b'RDEF']
    nc,co,nr,ro,target,flags,creator = words(raw,0,7)
    require(target == (0xfffe0400 if stage == 'vertex' else 0xffff0400), 'layout-rdef-stage')
    require(nc <= 14 and nr <= 160, 'layout-table-count')
    region(raw,co,nc*24); region(raw,ro,nr*32)
    require((not nc or co>=28) and (not nr or ro>=28), 'layout-table-offset')
    resources, seen = [], set()
    for i in range(nr):
        no,kind,ret,dim,samples,slot,count,rflags = words(raw,ro+32*i,8)
        require(kind in (0,2,3), 'layout-resource-type-profile')
        limit = {0:14,2:128,3:16}[kind]
        require(1 <= count <= limit and slot <= limit-count, 'layout-resource-register-bound')
        label = name(raw,no)
        for register in range(slot,slot+count):
            require((kind,register) not in seen, 'layout-overlapping-registers')
            seen.add((kind,register))
        resources.append(dict(name=label,type=kind,returnType=ret,dimension=dim,samples=samples,
            slot=slot,count=count,flags=rflags))
    buffers, buffer_names = [], set()
    for i in range(nc):
        no,nv,vo,size,bflags,kind = words(raw,co+24*i,6)
        label = name(raw,no)
        require(label not in buffer_names and kind == 0 and size <= 65536 and nv <= 4096, 'layout-cbuffer-profile')
        buffer_names.add(label)
        matched = [r for r in resources if r['type']==0 and r['name']==label]
        require(len(matched)==1 and matched[0]['count']==1, 'layout-cbuffer-resource-link')
        region(raw,vo,nv*24)
        require(not nv or vo>=28, 'layout-variable-table-offset')
        variables, variable_names = [], set()
        for j in range(nv):
            vn,start,length,vflags,to,default = words(raw,vo+24*j,6)
            text = name(raw,vn)
            require(text not in variable_names and start<=size and length<=size-start and length>0, 'layout-variable-span')
            variable_names.add(text)
            require(to>=28, 'layout-type-offset')
            cls,typ,rows,columns,elements,members,member_offset = struct.unpack('<6HI',region(raw,to,16))
            require(cls<=3 and typ in (1,2,3,19) and 1<=rows<=4 and 1<=columns<=4 and elements<=4096
                    and members==0 and member_offset==0, 'layout-variable-type-profile')
            default_bits = region(raw,default,length).hex() if default else None
            variables.append(dict(name=text,startOffset=start,bytes=length,flags=vflags,
                type=dict(classCode=cls,scalarCode=typ,rows=rows,columns=columns,elements=elements),
                defaultBits=default_bits))
        buffers.append(dict(name=label,slot=matched[0]['slot'],bytes=size,flags=bflags,variables=variables))
    require({r['name'] for r in resources if r['type']==0} == buffer_names, 'layout-resource-buffer-completeness')

    def signature(raw):
        count,unknown = words(raw,0,2)
        require(count <= 32 and unknown == 8, 'layout-signature-profile')
        region(raw,8,24*count)
        result, seen = [], set()
        for i in range(count):
            no,index,system,component,register,masks = words(raw,8+24*i,6)
            label = name(raw,no)
            key = (label.lower(),index)
            require(key not in seen and component in (1,2,3) and (register<32 or register==0xffffffff)
                    and masks&~0xffff==0 and masks&0xf!=0 and masks&0xf0==0 and masks&0xf000==0,
                    'layout-signature-element')
            seen.add(key)
            result.append(dict(semantic=label,index=index,systemValue=system,componentType=component,
                register=register,mask=masks&15,readWriteMask=(masks>>8)&15))
        return result
    return dict(stage=stage,model=[4,0],creator=name(raw,creator),compileFlags=flags,
        resources=resources,buffers=buffers,inputs=signature(chunks[b'ISGN']),outputs=signature(chunks[b'OSGN']),
        shaderSemanticsQualified=False,gameResourceValuesKnown=False)
