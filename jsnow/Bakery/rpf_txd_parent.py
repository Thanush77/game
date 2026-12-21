# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded RBF0 CMapParentTxds data-only reader.

Independent narrow layout implementation. Primary format reference:
CodeWalker Rbf.cs f2f2e55989ffc5eba8366b72e3603c23da4fc442 and GtxdFile.cs
1d7932eacd07904323ce5969c85bb882c532dd79. Only structure/byte-string
records with no attributes are supported; other RBF behavior stops explicitly.
"""
import struct
from rpf_archive import require


def texture_parents(data):
    require(isinstance(data,bytes) and 4 <= len(data) <= 4*1048576 and data[:4]==b'RBF0','txd-rbf-input')
    at, descriptors, stack, root, nodes = 4, [], [], None, 0
    def read(n):
        nonlocal at
        require(0 <= n <= len(data)-at,'txd-rbf-truncated')
        value=data[at:at+n];at+=n;return value
    while at < len(data):
        index,kind=read(2)
        if index==255:
            require(kind==255 and bool(stack),'txd-rbf-close')
            stack.pop()
            if not stack:
                require(at==len(data),'txd-rbf-trailing-root');break
            continue
        if index==253:
            require(kind==255 and bool(stack),'txd-rbf-bytes')
            n,=struct.unpack('<i',read(4));require(0<n<=128,'txd-rbf-string-bound')
            stack[-1]['children'].append(read(n));nodes+=1
        else:
            require(kind==0 and index<=len(descriptors)<253,'txd-rbf-structure-descriptor')
            if index==len(descriptors):
                n,=struct.unpack('<h',read(2));require(0<n<=64,'txd-rbf-descriptor-name')
                descriptors.append(read(n).decode('ascii','strict'))
            require(read(6)==bytes(6),'txd-rbf-unsupported-attributes')
            node=dict(name=descriptors[index],children=[])
            if stack:stack[-1]['children'].append(node)
            else:require(root is None,'txd-rbf-second-root');root=node
            stack.append(node);nodes+=1
        require(len(stack)<=16 and nodes<=32768,'txd-rbf-tree-bound')
    require(root is not None and not stack and root['name']=='CMapParentTxds','txd-rbf-root')
    children=root['children'];require(len(children)==1 and isinstance(children[0],dict) and children[0]['name']=='txdRelationships','txd-rbf-relationship-profile')
    parents={}
    for item in children[0]['children']:
        require(isinstance(item,dict) and item['name'] in ('item','Item') and len(item['children'])==2,'txd-rbf-item-profile')
        fields={}
        for field in item['children']:
            require(isinstance(field,dict) and field['name'] in ('child','parent') and field['name'] not in fields and len(field['children'])==1,'txd-rbf-field-profile')
            value=field['children'][0]
            require(isinstance(value,bytes) and value[-1:]==b'\0' and b'\0' not in value[:-1],'txd-rbf-name-termination')
            name=value[:-1].decode('ascii','strict')
            require(0<len(name)<=64 and all(c.isalnum() or c in '_+-' for c in name),'txd-rbf-unsafe-name')
            fields[field['name']]=name
        child,parent=fields['child'].lower(),fields['parent'].lower()
        require(child not in parents or parents[child]==parent,'txd-rbf-conflicting-parent')
        parents[child]=parent
    for child in parents:
        current,seen=child,set()
        while current in parents:
            require(current not in seen and len(seen)<64,'txd-rbf-parent-cycle-or-depth')
            seen.add(current);current=parents[current]
    return dict(parents=parents,otherRBFBehaviorSupplied=False)
