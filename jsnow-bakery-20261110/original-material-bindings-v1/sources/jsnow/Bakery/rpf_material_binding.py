# SPDX-License-Identifier: GPL-3.0-or-later
"""Partial original-material -> original shader binding plan, with explicit gaps.

Only qualified float scalar/vector spans are emitted. Dynamic state, missing
parameters and sampler/texture resolution remain explicit; no zero-filled
constant buffer or invented game values can be mistaken for a ready draw.
"""
from pathlib import PurePosixPath

from rage_fxc_effect import name_hash
from rpf_archive import UnsupportedRPF, require
from rpf_material import Material


def binding_plan(material, effect, layout):
    require(isinstance(material,Material), 'material-binding-type')
    require(name_hash(PurePosixPath(effect['fxc']).stem)==material.shader_hash, 'material-effect-identity')
    variables = [v for group in effect['variableGroups'] for v in group]
    parameters = {p.name_hash:p for p in material.parameters}
    require(len(parameters)==len(material.parameters), 'material-binding-duplicate-parameter')
    named = {}
    for parameter in material.parameters:
        candidates=[v for v in variables if name_hash(v['name'])==parameter.name_hash]
        require(len(candidates)<=1,'material-effect-name-hash-collision')
        if candidates:
            named[candidates[0]['name']] = (parameter,candidates[0])
    spans, missing, resources, used = [], [], [], set()
    for buffer in layout['buffers']:
        for variable in buffer['variables']:
            if not variable['flags'] & 2:
                continue
            name=variable['name']
            target=dict(buffer=buffer['name'],slot=buffer['slot'],name=name,
                        offset=variable['startOffset'],bytes=variable['bytes'])
            if name not in named:
                missing.append(dict(**target,reason='requires-original-runtime-value'))
                continue
            parameter,definition=named[name]
            type_=variable['type']
            if type_['classCode'] not in (0,1) or type_['scalarCode']!=3 or type_['rows']!=1 or type_['elements']:
                raise UnsupportedRPF('material-constant-type-recipe')
            columns=type_['columns']
            require(1<=columns<=4 and variable['bytes']==columns*4 and definition['type']==columns+1
                    and definition['count']==0 and parameter.vector_count==1
                    and len(parameter.vector_bits)==16, 'material-constant-scalar-vector-layout')
            require(definition['buffer_name']==buffer['name'] and definition['buffer_hash']==name_hash(buffer['name'])
                    and definition['raw_offset']+(definition['variant']<<8)==variable['startOffset'],
                    'material-constant-original-effect-layout')
            require(0<=target['offset']<=buffer['bytes'] and target['bytes']<=buffer['bytes']-target['offset'],
                    'material-constant-target-range')
            used.add(parameter.name_hash)
            spans.append(dict(**target,nameHash=parameter.name_hash,source='original-material-vector',
                bits=parameter.vector_bits[:variable['bytes']].hex(),
                retainedVectorPaddingBits=parameter.vector_bits[variable['bytes']:].hex()))
    for resource in layout['resources']:
        if resource['type'] not in (2,3):
            continue
        target=dict(name=resource['name'],kind='texture' if resource['type']==2 else 'sampler',
                    slot=resource['slot'],count=resource['count'])
        if resource['name'] not in named:
            resources.append(dict(**target,source='requires-original-runtime-resource',resolved=False))
            continue
        parameter,definition=named[resource['name']]
        require(parameter.vector_count==0 and definition['type']==6, 'material-texture-parameter-type')
        used.add(parameter.name_hash)
        resources.append(dict(**target,nameHash=parameter.name_hash,source='original-material-texture-reference',
            originalName=parameter.texture_name,originalNull=parameter.texture_is_null,
            rawEffectStateBits=definition['raw_default_values_hex'],resolved=False))
    return dict(shaderHash=material.shader_hash,stage=layout['stage'],knownConstantSpans=spans,
        requiredRuntimeConstants=missing,resources=resources,
        otherMaterialParameterHashes=sorted(set(parameters)-used),
        constantBuffersAssembled=False,samplerStateMeaningQualified=False,completeDrawReady=False)
