# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only dependency experiment for a closed, straight-line SM4 DXBC subset.

This emits candidate dependencies, not transformed code or a reuse admission.
Component dependencies are conservative. A constant-buffer dependency means
uniform *within that invocation context*, never immutable across game frames.
No runtime, source shader, native translator or Play gate is changed here.

Token reference: Microsoft's DirectX-Headers D3D12TokenizedProgramFormat.hpp.
The existing bounded container reader is reused; checksum/semantic equivalence
and runtime resource values are not established by this analysis.
"""
from dataclasses import dataclass
import hashlib
import struct

from rage_fxc import dxbc, require


PROFILE = 'dxbc-sm40-straightline-dependency-audit-v1'
# Number of sources for component-wise operations; values are never evaluated.
COMPONENT = {0: 2, 1: 2, 14: 2, 24: 2, 25: 1, 26: 1, 27: 1, 28: 1,
             29: 2, 30: 2, 32: 2, 33: 2, 34: 2, 35: 3, 36: 2, 37: 2,
             39: 2, 40: 1, 41: 2, 42: 2, 43: 1, 47: 1, 49: 2, 50: 3,
             51: 2, 52: 2, 54: 1, 55: 3, 56: 2, 57: 2, 59: 1, 60: 2,
             64: 1, 65: 1, 66: 1, 67: 1, 68: 1, 75: 1, 79: 2, 80: 2,
             82: 3, 83: 2, 84: 2, 85: 2, 86: 1, 87: 2}
DOT = {15: 2, 16: 3, 17: 4}
MULTI = {38: 2, 77: 1, 78: 2, 81: 2}
DECL = {88, 89, 90, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 106}


@dataclass(frozen=True)
class Operand:
    kind: int
    components: int
    selection: int
    mask: int
    swizzle: tuple
    indices: tuple


def analyze(data, stage):
    require(stage in ('vertex', 'pixel'), 'audit-stage')
    require(dxbc(data, 1 if stage == 'vertex' else 0) == (4, 0), 'audit-model')
    words = None
    for i in range(struct.unpack_from('<I', data, 28)[0]):
        at = struct.unpack_from('<I', data, 32 + 4 * i)[0]
        tag, size = struct.unpack_from('<4sI', data, at)
        if tag in (b'SHDR', b'SHEX'):
            words = struct.unpack_from('<' + 'I' * (size // 4), data, at + 8)
    require(words is not None and len(words) <= 16384, 'audit-word-bound')
    inputs, outputs, buffers, textures, samplers = {}, {}, {}, {}, set()
    state, nodes, effects = {}, [], []
    temps, running, returned, pos = 0, False, False, 2

    def operand(cursor, end):
        require(cursor < end, 'audit-operand-extent')
        token = words[cursor]; cursor += 1
        components, selection = token & 3, (token >> 2) & 3
        kind, dimensions = (token >> 12) & 255, (token >> 20) & 3
        require(components != 3 and (components != 2 or selection != 3), 'audit-components')
        if token >> 31:
            require(cursor < end, 'audit-operand-extension')
            ext = words[cursor]; cursor += 1
            require((ext & 63) == 1 and (ext >> 6) <= 3, 'audit-operand-modifier')
        indices = []
        for d in range(dimensions):
            require((token >> (22 + 3*d)) & 7 == 0, 'audit-dynamic-or-wide-index')
            require(cursor < end and words[cursor] < 4096, 'audit-index-bound')
            indices.append(words[cursor]); cursor += 1
        if kind == 4:
            count = 1 if components == 1 else 4 if components == 2 else 0
            require(dimensions == 0 and count and count <= end-cursor, 'audit-immediate')
            cursor += count
        require(kind in (0, 1, 2, 4, 6, 7, 8, 13), 'audit-operand-kind')
        swizzle = ((0,)*4 if components == 1 else ((token >> 4) & 3,)*4
                   if selection == 2 else tuple((token >> (4 + 2*j)) & 3 for j in range(4))
                   if selection == 1 else (0, 1, 2, 3))
        return Operand(kind, components, selection, 1 if components == 1 else (token >> 4) & 15,
                       swizzle, tuple(indices)), cursor

    def slot(a, kind):
        require(a.kind == kind and len(a.indices) == 1 and a.indices[0] < 128, 'audit-register')
        return a.indices[0]

    def read(a, lane):
        if a.kind == 4:
            return frozenset(), frozenset()
        require(a.kind not in (6, 7, 13) and a.components in (1, 2)
                and (a.components == 1 or a.selection in (1, 2)), 'audit-source-selection')
        c = a.swizzle[lane]
        if a.kind in (0, 2):
            n = slot(a, a.kind)
            require((a.kind, n, c) in state, 'audit-uninitialized-component')
            return state[(a.kind, n, c)]
        if a.kind == 1:
            n = slot(a, 1)
            require(n in inputs and inputs[n] >> c & 1, 'audit-undeclared-input')
            return frozenset({f'input:{n}:{c}'}), frozenset()
        require(a.kind == 8 and len(a.indices) == 2, 'audit-constant-address')
        n, vector = a.indices
        require(n in buffers and vector < buffers[n], 'audit-constant-bound')
        return frozenset({f'cb:{n}:{vector}:{c}'}), frozenset()

    def merge(values):
        dependencies, producers = set(), set()
        for deps, origins in values:
            dependencies.update(deps); producers.update(origins)
        return frozenset(dependencies), frozenset(producers)

    def destinations(a):
        if a.kind == 13:
            require(not a.indices and a.components == 0, 'audit-null-destination')
            return []
        n = slot(a, a.kind)
        require(a.components == 2 and a.selection == 0 and a.mask, 'audit-destination-mask')
        require((a.kind == 0 and n < temps) or
                (a.kind == 2 and n in outputs and a.mask & ~outputs[n] == 0), 'audit-destination')
        return [(a.kind, n, c) for c in range(4) if a.mask >> c & 1]

    while pos < len(words):
        start, token = pos, words[pos]
        size, op = (token >> 24) & 127, token & 2047
        require(not returned and 1 <= size <= len(words)-pos, 'audit-instruction-extent-or-after-return')
        require(token >> 31 == 0, 'audit-opcode-extension')
        end, pos = start + size, start + 1
        require(len(nodes) < 4096, 'audit-node-bound')
        if op in DECL:
            require(not running, 'audit-late-declaration')
            if op == 104:
                require(end-pos == 1 and temps == 0 and 0 < words[pos] <= 4096, 'audit-temp-declaration')
                temps = words[pos]; pos += 1
            elif op == 106:
                pass
            else:
                a, pos = operand(pos, end)
                if op == 89:
                    require(a.kind == 8 and len(a.indices) == 2, 'audit-cb-declaration')
                    n, count = a.indices
                    require(n < 14 and 0 < count <= 4096 and n not in buffers, 'audit-cb-declaration-bound')
                    buffers[n] = count
                elif op in (88, 90):
                    n = slot(a, 7 if op == 88 else 6)
                    if op == 88:
                        require(n not in textures and end-pos == 1, 'audit-texture-declaration')
                        textures[n] = (token >> 11) & 31; pos += 1
                    else:
                        require(n < 16 and n not in samplers, 'audit-sampler-declaration'); samplers.add(n)
                else:
                    table, kind = (inputs, 1) if op < 101 else (outputs, 2)
                    n = slot(a, kind)
                    require(n < 32 and a.components == 2 and a.selection == 0 and a.mask
                            and not (table.get(n, 0) & a.mask), 'audit-interface-declaration')
                    table[n] = table.get(n, 0) | a.mask
                    if op in (96, 97, 99, 100, 102, 103):
                        require(end-pos == 1, 'audit-system-declaration'); pos += 1
        elif op == 62:
            require(pos == end and end == len(words), 'audit-final-return')
            returned = True
        elif op == 58:
            running = True
        elif op == 13:
            require(stage == 'pixel', 'audit-discard-stage')
            running = True
            a, pos = operand(pos, end)
            deps, origins = read(a, 0)
            effects.append(dict(kind='coverage-discard', tokenOffset=start,
                                dependencies=sorted(deps), producers=sorted(origins)))
        else:
            running = True
            require(op in COMPONENT or op in DOT or op in MULTI or op == 69,
                    f'audit-unsupported-opcode:{op}@{start}')
            nd = 2 if op in MULTI else 1
            ns = COMPONENT.get(op, 2 if op in DOT else MULTI.get(op, 3))
            args = []
            for _ in range(nd + ns):
                a, pos = operand(pos, end); args.append(a)
            dests = [destinations(a) for a in args[:nd]]
            sources = args[nd:]
            # Gather every source before any destination mutates: aliases and
            # partial writes obey the original instruction's simultaneous read.
            prepared = []
            for dest in dests:
                for address in dest:
                    lane = address[2]
                    if op == 69:
                        require(stage == 'pixel', 'audit-implicit-sample-stage')
                        coords, texture, sampler = sources
                        t, s = slot(texture, 7), slot(sampler, 6)
                        require(t in textures and s in samplers, 'audit-unbound-sample')
                        require(textures[t] == 3, 'audit-sample-texture2d-profile')
                        deps, origins = merge(read(coords, c) for c in (0, 1))
                        deps |= frozenset({f'texture:{t}', f'sampler:{s}',
                                           'context:quad-derivatives', 'context:sampling'})
                    else:
                        lanes = range(DOT[op]) if op in DOT else (lane,)
                        deps, origins = merge(read(a, c) for a in sources for c in lanes)
                    prepared.append((address, deps, origins))
            for address, deps, origins in prepared:
                number = len(nodes)
                nodes.append(dict(id=number, tokenOffset=start, opcode=op,
                    destination=list(address), dependencies=sorted(deps), parents=sorted(origins)))
                state[address] = deps, frozenset({number})
        require(pos == end, 'audit-trailing-instruction-data')

    require(returned and outputs, 'audit-complete-return-and-output')
    output_values = []
    roots = set()
    for n, mask in sorted(outputs.items()):
        for c in range(4):
            if mask >> c & 1:
                require((2, n, c) in state, 'audit-unwritten-output')
                deps, origins = state[(2, n, c)]
                output_values.append(dict(register=n, component=c, dependencies=sorted(deps)))
                roots.update(origins)
    for effect in effects: roots.update(effect['producers'])
    live, pending = set(), list(roots)
    while pending:
        n = pending.pop()
        if n not in live:
            live.add(n); pending.extend(nodes[n]['parents'])
    for node in nodes:
        node['live'] = node['id'] in live
        node['scope'] = ('literal-only' if not node['dependencies'] else
                         'uniform-needs-exact-cbuffer-guard' if all(d.startswith('cb:') for d in node['dependencies'])
                         else 'invocation-or-resource-dependent')
    live_nodes = [n for n in nodes if n['live']]
    return dict(profile=PROFILE, shaderSHA256=hashlib.sha256(data).hexdigest(), stage=stage,
        componentNodes=len(nodes), liveComponentNodes=len(live_nodes),
        uniformCandidateComponentNodes=sum(n['scope'] == 'uniform-needs-exact-cbuffer-guard' for n in live_nodes),
        literalOnlyComponentNodes=sum(n['scope'] == 'literal-only' for n in live_nodes),
        dynamicComponentNodes=sum(n['scope'] == 'invocation-or-resource-dependent' for n in live_nodes),
        nodes=nodes, outputs=output_values, effects=effects,
        reuseAdmitted=False, transformedCode=False, runtimeBindingsKnown=False,
        shaderExecutionQualified=False, performanceQualified=False)
