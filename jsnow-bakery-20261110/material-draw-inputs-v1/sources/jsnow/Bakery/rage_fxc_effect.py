# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded structural rgxe effect records and pass-to-original-program links.

Independently implemented layout facts from dexyfex's FxcFile.cs. This does not
interpret raw variable layouts, pass-state codes, resource semantics or shaders.
No keys are embedded and no GPU pipeline is created by parsing these records.
"""
from dataclasses import dataclass
import hashlib

from rage_fxc import Reader, TYPES, require, shader_prefix


@dataclass(frozen=True)
class Effect:
    prefix: object
    buffer_groups: tuple
    variable_groups: tuple
    techniques: tuple
    trailer_sha256: str


def name_hash(name):
    """RAGE's documented lowercase ASCII Jenkins one-at-a-time name hash."""
    value = 0
    for byte in name.lower().encode('ascii'):
        value = (value + byte) & 0xffffffff
        value = (value + (value << 10)) & 0xffffffff
        value ^= value >> 6
    value = (value + (value << 3)) & 0xffffffff
    value ^= value >> 11
    return (value + (value << 15)) & 0xffffffff


def _buffer(reader):
    start = reader.at
    size = reader.integer(4)
    slots = tuple(reader.integer(2) for _ in TYPES)
    name = reader.text()
    require(name and size <= 65536, 'fxc-cbuffer-profile')
    return dict(offset=start, bytes=reader.at - start, name=name, name_hash=name_hash(name), size=size, slots=slots)


def _variable(reader):
    start = reader.at
    kind, count, slot, group = (reader.integer(1) for _ in range(4))
    name, semantic = reader.text(), reader.text()
    offset, variant = reader.integer(1), reader.integer(1)
    require(reader.read(2) == bytes(2) and name, 'fxc-variable-profile')
    buffer_hash = reader.integer(4)
    parameters = []
    for _ in range(reader.integer(1)):
        key, type_ = reader.text(), reader.integer(1)
        require(key and type_ in (0, 1, 2), 'fxc-variable-parameter-profile')
        # Integer/float values remain their exact four bits-bytes; NaNs and
        # signed integers are never normalized through a Python numeric cast.
        value = reader.text() if type_ == 2 else reader.read(4).hex()
        parameters.append((key, type_, value))
    raw_values = reader.read(reader.integer(1) * 4)
    return dict(offset_in_file=start, bytes=reader.at - start, type=kind, count=count, slot=slot, group=group,
                name=name, semantic=semantic, raw_offset=offset, variant=variant, buffer_hash=buffer_hash,
                parameters=tuple(parameters), raw_default_values_hex=raw_values.hex())


def effect_records(data):
    prefix = shader_prefix(data)
    reader = Reader(data)
    reader.at = prefix.trailer_offset
    buffers, variables = [], []
    for _ in range(2):
        buffers.append(tuple(_buffer(reader) for _ in range(reader.integer(1))))
        variables.append(tuple(_variable(reader) for _ in range(reader.integer(1))))
    # Duplicate hash definitions must agree. Never guess around collisions.
    catalog = {}
    for group in buffers:
        for buffer in group:
            previous = catalog.get(buffer['name_hash'])
            if previous is not None:
                require((previous['name'], previous['size'], previous['slots']) ==
                        (buffer['name'], buffer['size'], buffer['slots']), 'fxc-conflicting-cbuffer-hash')
            catalog[buffer['name_hash']] = buffer
    for group in variables:
        for variable in group:
            variable['buffer_name'] = catalog.get(variable['buffer_hash'], {}).get('name')
            variable['layout_semantics_validated'] = False
    programs = {(shader.stage, shader.slot): shader for shader in prefix.shaders}
    techniques, names = [], set()
    for _ in range(reader.integer(1)):
        start = reader.at
        name = reader.text()
        require(name and name not in names, 'fxc-technique-name')
        names.add(name)
        passes = []
        for _ in range(reader.integer(1)):
            at = reader.at
            indices = tuple(reader.integer(1) for _ in TYPES)
            bindings = []
            for stage, slot in zip(TYPES, indices):
                if not slot:
                    bindings.append(None)
                    continue
                shader = programs.get((stage, slot))
                require(shader is not None, 'fxc-technique-program-slot')
                bindings.append(dict(stage=stage, slot=slot, name=shader.name, offset=shader.offset,
                                     bytes=len(shader.bytecode), sha256=hashlib.sha256(shader.bytecode).hexdigest()))
            # State opcodes/values are real raw fields, not inferred Metal state.
            states = tuple((reader.integer(4), reader.integer(4)) for _ in range(reader.integer(1)))
            passes.append(dict(offset=at, bytes=reader.at - at, indices=indices, bindings=tuple(bindings),
                               raw_state_pairs=states, state_semantics_validated=False))
        techniques.append(dict(offset=start, bytes=reader.at - start, name=name, passes=tuple(passes)))
    require(reader.at == len(data), 'fxc-unparsed-effect-tail')
    return Effect(prefix, tuple(buffers), tuple(variables), tuple(techniques),
                  hashlib.sha256(data[prefix.trailer_offset:]).hexdigest())
