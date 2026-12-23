# SPDX-License-Identifier: GPL-3.0-or-later
"""Preserve bounded original YDD165 material hashes and parameter bits.

Independent legacy ShaderGroup/ShaderFX/ShaderParameter/TextureBase reader.
No invented defaults, parameter-name guesses, texture resolution, render-state
interpretation or dynamic game values. Layout references are sealed by proof.
"""
from dataclasses import dataclass
import math
import struct

from rpf_archive import MAX_PAYLOAD, UnsupportedRPF, require
from rpf_drawable import Reader

RECIPE = 'rpf7-ydd165-original-material-parameters-v1'
MAX_PARAMETERS = 16384


@dataclass(frozen=True)
class Parameter:
    name_hash: int
    vector_count: int
    address: int
    raw_descriptor: bytes
    vector_bits: bytes
    texture_name: str | None
    texture_is_null: bool


@dataclass(frozen=True)
class Material:
    group_address: int
    slot: int
    address: int
    shader_hash: int
    preset_hash: int
    render_bucket: int
    render_bucket_mask: int
    embedded_texture_dictionary: int
    raw_shader: bytes
    parameters: tuple


def materials(resource, group_address):
    rd = Reader(resource)
    if resource.version != 165:
        raise UnsupportedRPF('material-resource-version')
    group = rd.read(group_address, 64, system=True)
    texture_dictionary, pointer, count, capacity = struct.unpack_from('<QQHH', group, 8)
    require(count <= capacity <= 4096, 'material-group-count')
    if texture_dictionary:
        rd.read(texture_dictionary,64,system=True)
    slots = rd.read(pointer,count*8,system=True) if count else b''
    result, total_parameters, total_vector_bytes = [], 0, 0
    for slot, (address,) in enumerate(struct.iter_unpack('<Q', slots)):
        shader = rd.read(address,48,system=True)
        parameter_pointer, shader_hash = struct.unpack_from('<QI',shader)
        parameter_count,bucket,unknown,size,data_size = struct.unpack_from('<BBHHH',shader,16)
        preset_hash, = struct.unpack_from('<I',shader,24)
        bucket_mask, = struct.unpack_from('<I',shader,32)
        texture_count = shader[39]
        require(parameter_count > 0, 'material-empty-parameter-profile')
        total_parameters += parameter_count
        require(total_parameters <= MAX_PARAMETERS, 'material-total-parameter-bound')
        raw = rd.read(parameter_pointer,parameter_count*16,system=True)
        descriptors = [raw[index*16:(index+1)*16] for index in range(parameter_count)]
        types = [item[0] for item in descriptors]
        vector_size = sum(types)*16
        total_vector_bytes += vector_size
        require(total_vector_bytes <= MAX_PAYLOAD, 'material-total-vector-bound')
        expected_size = len(raw)+vector_size
        expected_data_size = (32+expected_size+4*parameter_count+15)&~15
        require(size==expected_size and data_size==expected_data_size, 'material-parameter-sizes')
        require(types.count(0)==texture_count, 'material-texture-count')
        rd.read(parameter_pointer,data_size,system=True)
        hashes = rd.read(parameter_pointer+expected_size,parameter_count*4,system=True)
        vectors_at, parameters, seen = parameter_pointer+len(raw), [], set()
        for index, descriptor in enumerate(descriptors):
            vector_count = descriptor[0]
            data_pointer, = struct.unpack_from('<Q',descriptor,8)
            name_hash, = struct.unpack_from('<I',hashes,index*4)
            require(name_hash not in seen,'material-duplicate-parameter-hash')
            seen.add(name_hash)
            bits, name, is_null = b'', None, False
            if vector_count:
                require(data_pointer==vectors_at,'material-inline-vector-pointer')
                bits = rd.read(data_pointer,vector_count*16,system=True)
                require(all(math.isfinite(x[0]) for x in struct.iter_unpack('<f',bits)), 'material-nonfinite-vector')
                vectors_at += len(bits)
            elif data_pointer:
                texture = rd.read(data_pointer,80,system=True)
                name = rd.string(struct.unpack_from('<Q',texture,40)[0])
            else:
                is_null = True
            parameters.append(Parameter(name_hash,vector_count,data_pointer,descriptor,bits,name,is_null))
        assert vectors_at==parameter_pointer+expected_size
        result.append(Material(group_address,slot,address,shader_hash,preset_hash,bucket,bucket_mask,
                               texture_dictionary,shader,tuple(parameters)))
    return tuple(result)
