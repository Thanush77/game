# SPDX-License-Identifier: GPL-3.0-or-later
"""Read plain Legacy YBN43 collision solids and prepare nominal-query BVHs.

Layout reference: CodeWalker Bounds.cs, revision
b5a471fee8d3956ea1158135c5504f0313ce8c02 (retained by the evidence receipt).
Independent reader. No protected input transformation or GTA engine response.
Units are source metres/Z-up. Materials, margins and child masks are retained,
not interpreted as an invented RAGE physical/filtering implementation.
"""
import hashlib
import math
import struct

from rpf_archive import Resource, MAX_PAYLOAD, require, uint

SYSTEM = 0x50000000
MAX_SHAPES, MAX_NODES = 1_000_000, 4096
IDENTITY = ((1.,0.,0.), (0.,1.,0.), (0.,0.,1.), (0.,0.,0.))


def add(a,b): return tuple(x+y for x,y in zip(a,b))
def sub(a,b): return tuple(x-y for x,y in zip(a,b))
def mul(a,s): return tuple(x*s for x in a)
def dot(a,b): return sum(x*y for x,y in zip(a,b))
def cross(a,b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def transformed(point, stack):
    for matrix in reversed(stack):
        point = tuple(sum(matrix[i][k]*point[i] for i in range(3))+matrix[3][k]
                      for k in range(3))
    require(all(math.isfinite(x) for x in point), 'collision-transform-overflow')
    return point


class Reader:
    def __init__(self, resource):
        require(isinstance(resource,Resource) and type(resource.body) is bytes,
                'collision-resource-type')
        require(resource.entry.name.endswith('.ybn'), 'collision-resource-name')
        require(resource.version == 43, 'collision-version-unsupported')
        require(len(resource.body) == resource.system_bytes+resource.graphics_bytes <= MAX_PAYLOAD,
                'collision-resource-size')
        self.resource = resource
        self.nodes, self.shapes = [], []
        self.vertices = 0

    def read(self, address, count):
        r=self.resource
        require(uint(address,0xffffffffffffffff) and uint(count,MAX_PAYLOAD)
                and SYSTEM <= address <= SYSTEM+r.system_bytes
                and count <= SYSTEM+r.system_bytes-address, 'collision-pointer-range')
        return r.body[address-SYSTEM:address-SYSTEM+count]

    def vec(self, raw, offset):
        v=struct.unpack_from('<3f',raw,offset)
        require(all(math.isfinite(x) for x in v), 'collision-nonfinite-vector')
        return v

    def matrix(self, raw):
        m=tuple(self.vec(raw,off) for off in (0,16,32,48))
        # Radius-bearing primitives currently support rigid placements only.
        require(all(abs(dot(m[i],m[j])-(1. if i==j else 0.)) <= 1e-5
                    for i in range(3) for j in range(3)), 'collision-transform-unsupported')
        return m

    def visit(self, address, stack=(), ancestors=(), flags1=None, flags2=None, parent=None):
        require(len(ancestors) <= 8 and address not in ancestors, 'collision-tree-cycle-or-depth')
        require(len(self.nodes) < MAX_NODES, 'collision-node-limit')
        head=self.read(address,112);kind=head[16]
        require(kind in (4,8,10), 'collision-bound-type-unsupported')
        margin=struct.unpack_from('<f',head,0x2c)[0]
        require(math.isfinite(margin) and margin >= 0, 'collision-margin')
        node=len(self.nodes)
        self.nodes.append(dict(address=address,kind=kind,parent=parent,flags1=flags1,flags2=flags2,
                               boxMin=self.vec(head,0x30),boxMax=self.vec(head,0x20),margin=margin))
        if kind != 10:
            self.geometry(address,stack,node,margin)
            return
        raw=self.read(address,176)
        cp,tp,t2p,bp,f1p,f2p=struct.unpack_from('<6Q',raw,0x70)
        n,capacity=struct.unpack_from('<HH',raw,0xa0)
        require(n <= capacity <= MAX_NODES, 'collision-child-count')
        if not n: return
        children=struct.unpack('<'+'Q'*n,self.read(cp,8*n))
        transforms=self.read(tp or t2p,n*64) if (tp or t2p) else None
        # Distinct current/previous placements require motion semantics.
        if tp and t2p:
            require(self.read(tp,n*64)==self.read(t2p,n*64), 'collision-moving-transform-unsupported')
        flagsA=self.read(f1p,n*8) if f1p else None
        flagsB=self.read(f2p,n*8) if f2p else None
        for i,child in enumerate(children):
            if not child: continue
            xf=self.matrix(transforms[i*64:i*64+64]) if transforms else IDENTITY
            self.visit(child,stack+(xf,),ancestors+(address,),
                       struct.unpack_from('<II',flagsA,i*8) if flagsA else None,
                       struct.unpack_from('<II',flagsB,i*8) if flagsB else None,node)

    def geometry(self,address,stack,node,margin):
        raw=self.read(address,0x130)
        pp=struct.unpack_from('<Q',raw,0x88)[0]
        quantum,centre=self.vec(raw,0x90),self.vec(raw,0xa0)
        require(all(q>=0 for q in quantum), 'collision-quantum')
        vp=struct.unpack_from('<Q',raw,0xb0)[0]
        nv,np=struct.unpack_from('<II',raw,0xd0)
        self.vertices += nv
        require(nv <= 65536 and self.vertices <= MAX_SHAPES
                and np <= MAX_SHAPES-len(self.shapes), 'collision-geometry-count')
        if not np: return
        require(nv>0, 'collision-missing-vertices')
        verts=[transformed(tuple(p[k]*quantum[k]+centre[k] for k in range(3)),stack)
               for p in struct.iter_unpack('<3h',self.read(vp,nv*6))]
        mp=struct.unpack_from('<Q',raw,0xf0)[0]
        mip=struct.unpack_from('<Q',raw,0x118)[0];nm=raw[0x120]
        require(nm>0, 'collision-missing-materials')
        materials=self.read(mp,max(nm,4)*8);indices=self.read(mip,np)
        polygons=self.read(pp,np*16)
        for i in range(np):
            p=polygons[i*16:i*16+16];kind=p[0]&7
            require(kind in (0,1,2,3,4), 'collision-polygon-type-unsupported')
            flags=()
            if kind==0:
                packed=struct.unpack_from('<3H',p,4)
                ids=tuple(v&0x7fff for v in packed);flags=tuple(bool(v&0x8000) for v in packed)
            elif kind==3:
                ids=struct.unpack_from('<4h',p,4)
            else:
                ids=(struct.unpack_from('<H',p,2)[0],)
                if kind in (2,4):ids+=(struct.unpack_from('<H',p,8)[0],)
            require(all(0<=v<nv for v in ids), 'collision-polygon-index')
            radius=struct.unpack_from('<f',p,4)[0] if kind in (1,2,4) else 0.
            require(math.isfinite(radius) and radius>=0, 'collision-radius')
            require(indices[i]<nm, 'collision-material-index')
            self.shapes.append(dict(kind=kind,node=node,polygon=i,vertices=tuple(verts[v] for v in ids),
                vertexFlags=flags,radius=radius,margin=margin,polygonHex=p.hex(),
                materialIndex=indices[i],materialHex=materials[indices[i]*8:indices[i]*8+8].hex()))


def collision_shapes(resource):
    rd=Reader(resource);rd.visit(SYSTEM)
    return dict(schema=1,sourceSHA256=hashlib.sha256(resource.body).hexdigest(),
                sourceBytes=len(resource.body),nodes=rd.nodes,shapes=rd.shapes,
                gameplayQualified=False,physicalResponseImplemented=False,
                filterSemanticsImplemented=False,units='metres-Z-up')


def box_edges(vertices):
    """CodeWalker nominal box convention from four alternating corners.

    The shortest quantized axis is reconstructed from the other two, as in
    Bounds.cs RayIntersectPolygons. This is a geometry query convention, not
    validation of RAGE's solver/contact margins.
    """
    a,b,c,d=vertices
    e1=mul(sub(add(c,d),add(a,b)),.5)
    edges=[e1,sub(c,add(a,e1)),sub(d,add(a,e1))]
    sizes=[math.sqrt(dot(e,e)) for e in edges]
    require(all(s>1e-12 for s in sizes), 'collision-degenerate-box-unsupported')
    axes=[mul(e,1/s) for e,s in zip(edges,sizes)]
    if sizes[0]<sizes[1] and sizes[0]<sizes[2]: axes[0]=cross(axes[1],axes[2])
    elif sizes[1]<sizes[2]: axes[1]=cross(axes[2],axes[0])
    else: axes[2]=cross(axes[0],axes[1])
    require(abs(dot(axes[0],cross(axes[1],axes[2])))>1e-8,
            'collision-degenerate-box-unsupported')
    return tuple(mul(e,s) for e,s in zip(axes,sizes))


def f32(v):
    require(math.isfinite(v), 'collision-pack-nonfinite')
    try: result=struct.unpack('<f',struct.pack('<f',v))[0]
    except OverflowError as e: raise ValueError('collision-pack-overflow') from e
    require(math.isfinite(result), 'collision-pack-overflow')
    return result


def outward(v,up):
    x=f32(v)
    if (up and x<v) or (not up and x>v):
        bits=struct.unpack('<I',struct.pack('<f',x))[0]
        if x==0.:bits=1 if up else 0x80000001
        else:bits += 1 if ((x>0)==up) else -1
        x=struct.unpack('<f',struct.pack('<I',bits))[0]
    require(math.isfinite(x), 'collision-bounds-overflow')
    return x


def prepare_collision(scene):
    """JSCL0001: header24, shape80, node40; conservative BVH, leaves <=8.

    Shape floats: four xyz slots; radius, margin, zero, zero. Box slots contain
    corner plus three edges; other shapes contain vertices. Tree nodes contain
    min/max, escape index, first shape, count, zero. Source IDs survive sorting.
    """
    require(scene.get('units')=='metres-Z-up' and 0<len(scene['shapes'])<=MAX_SHAPES,
            'collision-pack-scene')
    items=[]
    for identity,s in enumerate(scene['shapes']):
        kind=s['kind'];v=s['vertices']
        points=(v[0],)+box_edges(v) if kind==3 else v
        if kind==4:require(dot(sub(v[1],v[0]),sub(v[1],v[0]))>1e-24,
                           'collision-degenerate-cylinder-unsupported')
        flat=[f32(x) for p in points for x in p]
        flat += [0.]*(12-len(flat))+[f32(s['radius']),f32(s['margin']),0.,0.]
        p=[tuple(flat[j:j+3]) for j in range(0,12,3)]
        if kind==3:
            samples=[add(p[0],tuple(sum(p[j+1][k] for j in range(3) if mask&(1<<j))
                                   for k in range(3))) for mask in range(8)]
        else:samples=p[:len(v)]
        radius=flat[12] if kind in (1,2,4) else 0.
        low=tuple(outward(min(p[k] for p in samples)-radius,False) for k in range(3))
        high=tuple(outward(max(p[k] for p in samples)+radius,True) for k in range(3))
        packed=struct.pack('<4I16f',kind,identity,s['node'],s['polygon'],*flat)
        items.append((packed,low,high,identity))
    ordered,nodes=[],[]
    def split(items,depth=0):
        require(depth<=32, 'collision-bvh-depth')
        low=tuple(min(a[1][k] for a in items) for k in range(3))
        high=tuple(max(a[2][k] for a in items) for k in range(3))
        index=len(nodes);nodes.append(None)
        first,count=0,0
        if len(items)<=8:
            first=len(ordered);count=len(items);ordered.extend(a[0] for a in items)
        else:
            axis=max(range(3),key=lambda k:high[k]-low[k])
            items=sorted(items,key=lambda a:(a[1][axis]+a[2][axis],a[3]))
            mid=len(items)//2;split(items[:mid],depth+1);split(items[mid:],depth+1)
        nodes[index]=struct.pack('<6f4I',*low,*high,len(nodes),first,count,0)
    split(items)
    return struct.pack('<8s4I',b'JSCL0001',len(ordered),len(nodes),0,0)+b''.join(ordered)+b''.join(nodes)
