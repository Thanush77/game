"""Bounded offline CEMS shader-generation candidate; no phone JIT or loader.

Initial profile: one straight-line fragment program, float32 vec4 input/output,
constant vec4 values, load/store/copy/negate/add/subtract/multiply. No resources,
branches, dynamic indexing, helpers, barriers, specialization or unknown opcodes.
This is not the production DXBC-to-Metal recipe or a general SPIR-V validator.
"""
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = ROOT / 'ThirdParty/cems-shadergen'
PROFILE = 'cems-offline-fragment-vec4-arithmetic-v1'
MAX_WORDS, MAX_IDS = 4096, 256


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def upstream_sources():
    record = json.loads((UPSTREAM / 'provenance.json').read_text())
    require(record['revision'] == 'f3785ae366bc0bf8c19d21824a8ae30789013c9c', 'CEMS revision')
    for name, expected in record['filesSHA256'].items():
        path = UPSTREAM / name
        require(not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest() == expected,
                'CEMS source identity: ' + name)
    return record


def validate(data):
    require(isinstance(data, bytes) and 20 <= len(data) <= MAX_WORDS * 4 and len(data) % 4 == 0,
            'SPIR-V byte bound/alignment')
    words = list(struct.unpack('<' + 'I' * (len(data) // 4), data))
    require(words[0] == 0x07230203 and words[1] == 0x00010000 and words[4] == 0, 'SPIR-V header/profile')
    bound = words[3]
    require(1 < bound <= MAX_IDS, 'SPIR-V ID bound')
    types, values, variables, constants, definitions = {}, {}, {}, {}, set()
    instructions, locations = [], {}
    entry = mode = memory = capability = None
    function = label = None
    phase, stores = 0, 0

    def identifier(n):
        require(0 < n < bound, 'SPIR-V ID range')
        return n

    def define(n):
        identifier(n)
        require(n not in definitions, 'duplicate SPIR-V result')
        definitions.add(n)

    def typed(n, kind):
        require(types.get(n, (None,))[0] == kind, 'unsupported/type mismatch')

    def value(n, type_id):
        require(values.get(n) == type_id, 'value type/use-before-definition')

    offset = 5
    while offset < len(words):
        header = words[offset]
        count, op = header >> 16, header & 65535
        require(0 < count <= len(words) - offset, 'SPIR-V instruction extent')
        a = words[offset + 1:offset + count]
        instructions.append((op, count, offset))
        require(len(instructions) <= 512, 'SPIR-V instruction count')
        require(phase != 4, 'instructions after function end')
        if op in (14, 15, 16, 17, 19, 22, 23, 32, 33, 43, 44, 59, 71):
            require(phase == 0, 'module declaration inside function')
        if op == 17:
            require(a == [1] and capability is None, 'Shader capability only')
            capability = 1
        elif op == 14:
            require(a == [0, 1] and memory is None, 'Logical GLSL450 memory model only')
            memory = 1
        elif op == 15:
            require(len(a) == 6 and a[0] == 4 and a[2:4] == [0x6e69616d, 0]
                    and entry is None, 'one main fragment entry')
            for n in (a[1], a[4], a[5]): identifier(n)
            require(a[4] != a[5], 'entry interface duplication')
            entry = (a[1], a[4], a[5])
        elif op == 16:
            require(len(a) == 2 and a[1] == 7 and mode is None, 'OriginUpperLeft only')
            mode = identifier(a[0])
        elif op == 71:
            require(len(a) == 3 and a[1:] == [30, 0], 'Location 0 decoration only')
            identifier(a[0])
            require(a[0] not in locations, 'duplicate location')
            locations[a[0]] = 0
        elif op == 19:
            require(len(a) == 1, 'void type extent'); define(a[0]); types[a[0]] = ('Void',)
        elif op == 22:
            require(len(a) == 2 and a[1] == 32, 'float32 only'); define(a[0]); types[a[0]] = ('Float',)
        elif op == 23:
            require(len(a) == 3 and a[2] == 4, 'vec4 only'); typed(a[1], 'Float')
            define(a[0]); types[a[0]] = ('Vector', a[1])
        elif op == 32:
            require(len(a) == 3 and a[1] in (1, 3), 'input/output pointers only'); typed(a[2], 'Vector')
            define(a[0]); types[a[0]] = ('Pointer', a[2], a[1])
        elif op == 33:
            require(len(a) == 2, 'void/no-argument function only'); typed(a[1], 'Void')
            define(a[0]); types[a[0]] = ('Function', a[1])
        elif op == 43:
            require(len(a) == 3, 'float constant extent'); typed(a[0], 'Float'); define(a[1])
            values[a[1]], constants[a[1]] = a[0], [a[2]]
        elif op == 44:
            require(len(a) == 6, 'constant vec4 extent'); typed(a[0], 'Vector'); define(a[1])
            for n in a[2:]:
                value(n, types[a[0]][1]); require(n in constants, 'constant constituent')
            values[a[1]], constants[a[1]] = a[0], [constants[n][0] for n in a[2:]]
        elif op == 59:
            require(len(a) == 3, 'no variable initializers'); typed(a[0], 'Pointer')
            require(a[2] == types[a[0]][2], 'variable storage type')
            define(a[1]); variables[a[1]] = (types[a[0]][1], a[2])
        elif op == 54:
            require(phase == 0 and len(a) == 4 and a[2] == 0, 'one plain function')
            typed(a[0], 'Void'); typed(a[3], 'Function')
            require(types[a[3]][1] == a[0], 'function return type'); define(a[1])
            function, phase = a[1], 1
        elif op == 248:
            require(phase == 1 and len(a) == 1, 'one entry block'); define(a[0]); label, phase = a[0], 2
        elif op == 61:
            require(phase == 2 and len(a) == 3, 'unmodified input load only')
            typed(a[0], 'Vector'); require(variables.get(a[2]) == (a[0], 1), 'input load type')
            define(a[1]); values[a[1]] = a[0]
        elif op in (83, 127, 129, 131, 133):
            require(phase == 2 and len(a) == (3 if op in (83, 127) else 4), 'arithmetic extent/block')
            typed(a[0], 'Vector')
            for n in a[2:]: value(n, a[0])
            define(a[1]); values[a[1]] = a[0]
        elif op == 62:
            require(phase == 2 and len(a) == 2, 'plain output store only')
            require(a[0] in variables and variables[a[0]][1] == 3, 'output store target')
            value(a[1], variables[a[0]][0]); stores += 1
        elif op == 253:
            require(phase == 2 and not a and stores == 1, 'one output store before return'); phase = 3
        elif op == 56:
            require(phase == 3 and not a, 'function end after return'); phase = 4
        else:
            raise ValueError('unsupported SPIR-V opcode ' + str(op))
        offset += count
    require(capability and memory and entry and mode == function == entry[0] and label and phase == 4,
            'complete module/entry binding')
    require(len(variables) == 2 and set(variables) == set(entry[1:]) and set(locations) == set(variables),
            'exact decorated interface')
    input_ids = [n for n, (_, storage) in variables.items() if storage == 1]
    output_ids = [n for n, (_, storage) in variables.items() if storage == 3]
    require(len(input_ids) == len(output_ids) == 1, 'one input and one output')
    require(variables[input_ids[0]][0] == variables[output_ids[0]][0], 'same input/output vec4 type')
    return dict(words=words, bound=bound, types=types, values=values, variables=variables,
                constants=constants, instructions=instructions, entry=function,
                input=input_ids[0], output=output_ids[0])


def offline_generator_source():
    upstream_sources()
    source = (UPSTREAM / 'icd/jit.cpp').read_text()
    for include in ('#include <dlfcn.h>\n', '#include <sys/stat.h>\n', '#include <unistd.h>\n'):
        require(source.count(include) == 1, 'generator extraction anchor'); source = source.replace(include, '')
    start = source.index('\nuint64_t fnv1a(')
    entry = source.index('\nstd::string generate(')
    end = source.index('\njsnow_jit::ShaderFn compile(')
    # The copied prefix is inside the anonymous namespace. Retain only the
    # text generator; no cache, shell compiler, dynamic loader or interpreter.
    result = source[:start] + '\n} // namespace\n' + source[entry:end] + '\n} // namespace jit\n'
    require(all(s not in result for s in ('std::system', 'dlopen(', 'dlsym(', 'cacheDir(', 'access(')),
            'runtime compiler/loader escaped extraction')
    return result


def driver_source(module):
    def numbers(xs): return ','.join(str(x) + 'u' for x in xs)
    b = module['bound']
    out = ['#include "spirv.hpp"', '#include "jit.hpp"', '#include <iostream>', '#include <stdexcept>',
           'spv::Module::Serial::Serial() : v(1) {}',
           'void spv::bufferLayout(const spv::Module&,uint32_t,uint32_t,uint32_t,bool,std::vector<uint32_t>&)'
           '{throw std::runtime_error("buffer layout outside arithmetic profile");}',
           'int main(){ spv::Module m;',
           f'm.bound={b};m.words={{{numbers(module["words"])}}};',
           f'm.types.resize({b});m.vars.resize({b});m.isVar.resize({b});m.constVal.resize({b});',
           f'm.isConst.resize({b});m.resultType.resize({b});m.labelInst.assign({b},-1);m.functionInst.assign({b},-1);',
           f'm.entryFunction={module["entry"]};m.executionModel=4;']
    for n, t in sorted(module['types'].items()):
        out.append(f'm.types[{n}].kind=spv::Kind::{t[0]};')
        if t[0] in ('Float', 'Vector'): out.append(f'm.types[{n}].isFloatScalarBased=true;')
        if t[0] in ('Vector', 'Pointer'):
            out.append(f'm.types[{n}].elem={t[1]};')
        if t[0] == 'Vector': out.append(f'm.types[{n}].count=4;m.types[{n}].comps=4;')
        if t[0] == 'Pointer': out.append(f'm.types[{n}].storage={t[2]};')
    for n, t in module['values'].items(): out.append(f'm.resultType[{n}]={t};')
    for n, c in module['constants'].items():
        out.append(f'm.isConst[{n}]=1;m.constVal[{n}]={{{numbers(c)}}};')
    for n, (t, storage) in module['variables'].items():
        out.append(f'm.isVar[{n}]=1;m.vars[{n}].id={n};m.vars[{n}].type={t};m.vars[{n}].storage={storage};m.vars[{n}].location=0;')
    for i, (op, wc, at) in enumerate(module['instructions']):
        out.append(f'm.insts.push_back({{{op},{wc},{at}}});')
        if op == 54: out.append(f'm.functionInst[{module["entry"]}]={i};')
        if op == 248: out.append(f'm.labelInst[{module["words"][at+1]}]={i};')
    out += ['std::string error;auto result=jit::generate(m,error);',
            'if(result.empty()){std::cerr<<error;return 3;}std::cout<<result;return 0;}']
    return '\n'.join(out) + '\n'


def kernel_source(generated, module, digest):
    require(len(digest) == 64 and all(c in '0123456789abcdef' for c in digest), 'kernel identity')
    symbol = 'jn_cems_' + digest
    require(generated.count('void jsnow_shader(') == 1 and generated.count('const int jsnow_shared_words = 0;') == 1,
            'generated entry/shared memory profile')
    generated = generated.replace('jsnow_shader', symbol).replace('jsnow_shared_words', symbol + '_shared')
    # CEMS emits a common helper prelude. Most helpers are intentionally unused
    # by this smaller profile; retain warnings and annotate those definitions.
    generated = generated.replace('static inline ', '[[maybe_unused]] static inline ')
    forbidden = ('ctx->rt->', 'ctx->push', 'ctx->shared', 'ctx->barrier', 'dlopen(', 'std::system')
    require(not any(x in generated for x in forbidden), 'resource/dynamic operation in arithmetic kernel')
    wrapper = f'''
#include <cstddef>
extern "C" int {symbol}_run(const float* input,size_t inCount,float* output,size_t outCount,uint32_t active) {{
  if(!input || !output || inCount!=32 || outCount!=32 || active>255) return 1;
  alignas(32) uint32_t in[32],out[32];std::memcpy(in,input,sizeof in);std::memcpy(out,output,sizeof out);
  uint32_t* slots[{module['bound']}]={{}};slots[{module['input']}]=in;slots[{module['output']}]=out;
  jsnow_jit::Ctx ctx={{}};ctx.storage=slots;ctx.active=active;
  {symbol}(&ctx);std::memcpy(output,out,sizeof out);return 0;
}}
'''
    return generated + wrapper, symbol + '_run'
