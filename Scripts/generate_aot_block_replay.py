#!/usr/bin/env python3
"""Compile a bounded subset of observed CPU blocks to ordinary C at build time.

This is an isolated replay experiment, not game conversion or a runtime JIT.
No game is changed; generated code remains in local experiment reports. Only
checked 32-bit ALU/shift, 32/64-bit MOV and terminal relative branches qualify.
Original source bytes are decoded independently by the verifier's interpreter.
"""
import argparse
import hashlib
import json
from pathlib import Path

HELPERS=r'''
#include "AotBlockReplay.h"
#include <string.h>
static inline uint32_t read32(const uint8_t *p) { uint32_t v;memcpy(&v,p,4);return v; }
static inline uint64_t read64(const uint8_t *p) { uint64_t v;memcpy(&v,p,8);return v; }
static inline void write32(uint8_t *p,uint32_t v) { memcpy(p,&v,4); }
static inline void write64(uint8_t *p,uint64_t v) { memcpy(p,&v,8); }
static inline int separate_view(const PCAotReplayState *s,const uint8_t *p,unsigned bytes) {
    uintptr_t state=(uintptr_t)s,view=(uintptr_t)p;
    return !bytes || (view>=state ? view-state>=sizeof(*s) : state-view>=bytes);
}
static inline uint8_t *memory(PCAotReplayState *s,uint64_t address,unsigned bytes,int write) {
    if(bytes<=s->data_bytes && address>=s->data_address && address-s->data_address<=s->data_bytes-bytes)
        return s->data+(address-s->data_address);
    if(!write && s->aux && bytes<=s->aux_bytes && address>=s->aux_address && address-s->aux_address<=s->aux_bytes-bytes)
        return s->aux+(address-s->aux_address);
    return 0;
}
// Always inlined: every block works on a local state copy, so LLVM can then
// drop flag results that a later instruction overwrites before any reader.
static inline __attribute__((always_inline)) uint32_t flags32(uint32_t flags,uint32_t z,uint32_t cf,uint32_t of,uint32_t af) {
    uint32_t parity=(uint32_t)!(__builtin_popcount(z&255)&1);
    return (flags&~0x8d5U)|cf|(parity<<2)|(af<<4)|((z==0)<<6)|((z>>31)<<7)|(of<<11);
}
static inline __attribute__((always_inline)) uint32_t alu32(PCAotReplayState *s,unsigned op,uint32_t x,uint32_t y) {
    uint32_t z=0,cf=0,of=0,af=0;uint64_t wide;
    switch(op) {
    case 0:case 2:wide=(uint64_t)x+y+(op==2 && (s->flags&1));z=(uint32_t)wide;
        cf=(uint32_t)(wide>>32);of=((z^x)&(z^y))>>31;af=((x^y^z)>>4)&1;break;
    case 3:case 5:case 7:wide=(uint64_t)y+(op==3 && (s->flags&1));z=x-(uint32_t)wide;
        cf=(uint64_t)x<wide;of=((x^y)&(x^z))>>31;af=((x^y^z)>>4)&1;break;
    case 1:z=x|y;break;case 4:z=x&y;break;case 6:z=x^y;break;
    }
    s->flags=flags32(s->flags,z,cf,of,af);return z;
}
static inline __attribute__((always_inline)) uint32_t shift32(PCAotReplayState *s,unsigned op,uint32_t x,unsigned n) {
    n&=31;if(!n)return x;
    uint32_t z,cf,of;
    if(op==5) { cf=(x>>(n-1))&1;z=x>>n;of=((z<<1)^z)>>31; }
    else if(op==7) { cf=(x>>(n-1))&1;z=(x>>n)|((x>>31) ? (UINT32_MAX<<(32-n)) : 0);of=0; }
    else { cf=(x>>(32-n))&1;z=x<<n;of=(z>>31)^cf; }
    s->flags=flags32(s->flags,z,cf,of,0);return z;
}
static inline int condition(uint32_t f,unsigned cc) {
    unsigned cf=f&1,pf=(f>>2)&1,zf=(f>>6)&1,sf=(f>>7)&1,of=(f>>11)&1;
    switch(cc) {
    case 0:return of;case 1:return !of;case 2:return cf;case 3:return !cf;
    case 4:return zf;case 5:return !zf;case 6:return cf||zf;case 7:return !(cf||zf);
    case 8:return sf;case 9:return !sf;case 10:return pf;case 11:return !pf;
    case 12:return sf!=of;case 13:return sf==of;case 14:return zf||(sf!=of);case 15:return !zf&&(sf==of);
    }return 0;
}
'''

def constant(value):
    return 'UINT64_C('+str(value&((1<<64)-1))+')'

def bounded_tables(block):
    """Prove small indexed read views with unchanged, fixed stack pointers.

    This is a conservative CPU data-flow proof, independent of the contents
    being read. A failed whole-view guard takes the original interpreter path
    before any native instructions retire. It never supplies substitute data.
    """
    operations=block['operations'];code=bytes.fromhex(block['code'])
    writes=[];pointers={};bounds={};views={};uses={};offset=0
    for i,op in enumerate(operations):
        kind,opcode=op['kind'],op['opcode'];raw=code[offset:offset+op['length']];offset+=op['length']
        if not kind:continue
        to_reg=(kind==1 and opcode==0x8b) or (kind==3 and bool(opcode&2))
        store=kind!=5 and not(kind==3 and (opcode>>3)&7==7) and not(kind==4 and op['alu']==7)
        if not op['registerOperand'] and not(op['base'] in (4,5) and op['index']==-1):
            # Only a read from a known pointer, with a proven bounded index.
            if store and not to_reg:return {},{}
            prefix=1 if raw[0] in range(0x40,0x50) else 0
            if raw[prefix]!=opcode or op['displacement'] or op['base'] not in pointers or op['index'] not in bounds:
                return {},{}
            modrm=raw[prefix+1];scale=(raw[prefix+2]>>6)&3 if modrm&7==4 else 0
            need=(bounds[op['index']]<<scale)+op['width']
            if need>64:return {},{}
            source=pointers[op['base']];views[source]=max(views.get(source,0),need);uses[i]=(source,scale)
        elif store and not to_reg and not op['registerOperand']:
            writes.append((op['base'],op['displacement'],op['width']))
        if store and (to_reg or op['registerOperand']):
            dest=op['reg'] if to_reg else op['rm'];pointers.pop(dest,None);bounds.pop(dest,None)
            if kind==1 and to_reg and op['width']==8 and not op['registerOperand'] and op['base'] in (4,5) and op['index']==-1:
                pointers[dest]=(op['base'],op['displacement'])
            elif kind==4 and op['width']==4 and op['registerOperand'] and op['alu']==4 and 0<=op['immediate']<=15:
                bounds[dest]=op['immediate']
    for (base,disp) in views:
        for wb,wd,ww in writes:
            # Distinct RSP/RBP expressions could still alias at runtime.
            if wb!=base or (wd<disp+8 and disp<wd+ww):return {},{}
    return views,uses

def compile_block(block,index):
    code=bytes.fromhex(block['code']);operations=block['operations']
    if not (block['replayable'] or block.get('syntheticMemoryInputs')) or not 2<=len(operations)<=64 or sum(o['length'] for o in operations)!=len(code):
        raise ValueError('Block is not an eligible complete replay')
    # Keep virtual registers/flags in a fresh local object. Guest data pointers
    # cannot alias that object, so LLVM can retain intermediate CPU state in
    # native registers instead of spilling it around every guest memory write.
    # Publish the exact completed prefix on either normal or faulting exits.
    lines=[f'static inline __attribute__((always_inline)) int block_{index}(PCAotReplayState *out) {{',
           '    if(!out)return 0;out->completed=0;',
           '    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||',
           '       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;',
           '    PCAotReplayState local=*out;PCAotReplayState *s=&local;int accepted=0;uint64_t start=s->ip;']
    changed_registers=set();changes_flags=False;dynamic_memory=False
    operands={}
    for i,op in enumerate(operations):
        kind,opcode=op['kind'],op['opcode']
        if kind:
            to_reg=(kind==1 and opcode==0x8b) or (kind==3 and bool(opcode&2))
            store=kind!=5 and not(kind==3 and (opcode>>3)&7==7) and not(kind==4 and op['alu']==7)
            destination=op['reg'] if to_reg else op['rm']
            if store and (to_reg or op['registerOperand']) and destination in(4,5):
                raise ValueError('Stack/base register changes require a different compiler subset')
            if store and (to_reg or op['registerOperand']):changed_registers.add(destination)
            if kind not in (1,2):changes_flags=True
        if not op['kind'] or op['registerOperand']:continue
        if op['width'] not in (4,8) or not -1<=op['base']<=15 or not -1<=op['index']<=15:raise ValueError('Unsupported memory addressing')
        name=f'mem_{i}';operands[i]=name;displacement=constant(op['displacement'])
        if op['base'] in (4,5) and op['index']==-1:
            lines.extend([f'    uint64_t address_{i}=s->reg[{op["base"]}]+{displacement};',
                f'    if(s->data_bytes<{op["width"]} || address_{i}<s->data_address || address_{i}-s->data_address>s->data_bytes-{op["width"]})return 0;',
                f'    uint8_t *{name}=s->data+(address_{i}-s->data_address);'])
    offsets=[];position=0
    for op in operations:
        offsets.append(position);position+=op['length']
    lines.append('    uint64_t next=s->ip+'+constant(len(code))+';')
    table_views,table_uses=bounded_tables(block)
    table_names={source:f'table_{i}' for i,source in enumerate(table_views)}
    for (base,disp),bytes_needed in table_views.items():
        name=table_names[(base,disp)]
        lines.extend([f'    uint64_t {name}_slot=s->reg[{base}]+{constant(disp)};',
            f'    if(s->data_bytes<8 || {name}_slot<s->data_address || {name}_slot-s->data_address>s->data_bytes-8)return 0;',
            f'    uint8_t *{name}=memory(s,read64(s->data+({name}_slot-s->data_address)),{bytes_needed},0);',
            f'    if(!{name})return 0;'])
    def operand(i,op):
        return f's->reg[{op["rm"]}]' if op['registerOperand'] else f'read{op["width"]*8}({operands[i]})'
    def store(i,op,to_reg,value):
        if to_reg or op['registerOperand']:
            return f's->reg[{op["reg"] if to_reg else op["rm"]}]={value};'
        return f'write{op["width"]*8}({operands[i]},{value});'
    for i,op in enumerate(operations):
        kind,opcode=op['kind'],op['opcode']
        lines.append(f'    s->ip=start+{offsets[i]};')
        if kind and not op['registerOperand'] and not(op['base'] in (4,5) and op['index']==-1):
            raw=code[offsets[i]:offsets[i]+op['length']];prefix=1 if raw[0] in range(0x40,0x50) else 0
            if raw[prefix]!=opcode:raise ValueError('Unsupported opcode prefix')
            modrm=raw[prefix+1];scale=(raw[prefix+2]>>6)&3 if modrm&7==4 else 0
            address=constant(op['displacement'])
            if op['base']>=0:address+=f'+s->reg[{op["base"]}]'
            if op['index']>=0:address+=f'+(s->reg[{op["index"]}]<<{scale})'
            write=int((kind in (1,2) and opcode!=0x8b) or kind==6 or (kind in (3,4) and
                not(kind==3 and opcode&2) and not((opcode>>3)&7==7 if kind==3 else op['alu']==7)))
            if i in table_uses:
                source,scale=table_uses[i]
                lines.append(f'    uint8_t *mem_{i}={table_names[source]}+(s->reg[{op["index"]}]<<{scale});')
            else:
                dynamic_memory=True
                lines.extend([f'    uint8_t *mem_{i}=memory(s,{address},{op["width"]},{write});',
                              f'    if(!mem_{i})goto publish;'])
        if kind==0:
            if i+1!=len(operations):raise ValueError('Non-terminal branch')
            if opcode in (0xe9,0xeb):lines.append('    next+='+constant(op['displacement'])+';')
            elif 0x70<=opcode<=0x7f or 0x180<=opcode<=0x18f:
                lines.append(f'    if(condition(s->flags,{opcode&15}))next+={constant(op["displacement"])};')
            else:raise ValueError('Unsupported noninteger instruction')
            lines.append(f'    s->completed={i+1};');continue
        if kind not in range(1,7) or (kind!=1 and op['width']!=4):raise ValueError('Unsupported operand width/kind')
        if kind in (1,2):
            to_reg=kind==1 and opcode==0x8b
            value=constant(op['immediate']&0xffffffff) if kind==2 else operand(i,op) if to_reg else f's->reg[{op["reg"]}]'
            if op['width']==4:value=f'(uint32_t)({value})'
            lines.append('    '+store(i,op,to_reg,value));lines.append(f'    s->completed={i+1};');continue
        to_reg=kind==3 and bool(opcode&2)
        x=f's->reg[{op["reg"]}]' if to_reg else operand(i,op)
        y=constant(op['immediate']) if kind in (4,6) else operand(i,op) if to_reg else f's->reg[{op["reg"]}]'
        alu=4 if kind==5 else (opcode>>3)&7 if kind==3 else op['alu']
        if kind==6 and alu not in (4,5,6,7):raise ValueError('Unsupported shift')
        function='shift32' if kind==6 else 'alu32'
        expression=f'{function}(s,{alu},(uint32_t)({x}),(uint32_t)({y}))'
        if kind==5 or (kind!=6 and alu==7):lines.append(f'    (void){expression};')
        else:lines.append('    '+store(i,op,to_reg,expression))
        lines.append(f'    s->completed={i+1};')
    lines.append('    s->ip=next;accepted=1;')
    if dynamic_memory:lines.append('publish:')
    lines.extend(f'    out->reg[{i}]=s->reg[{i}];' for i in sorted(changed_registers))
    if changes_flags:lines.append('    out->flags=s->flags;')
    lines.extend(['    out->ip=s->ip;out->completed=s->completed;return accepted;','}'])
    # Batch only a real branch back to the same original block. Every original
    # instruction still executes; guest budget/deadline boundaries are supplied
    # by the adapter. State stays local across iterations, then publishes once.
    count=len(operations)
    lines.extend([f'static unsigned batch_{index}(PCAotReplayState *out,unsigned budget,unsigned *blocks) {{',
        '    if(!out || !blocks)return 0;*blocks=0;out->completed=0;',
        '    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||',
        '       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;',
        f'    if(budget<{count})return 0;',
        '    PCAotReplayState local=*out;uint64_t start=local.ip;unsigned total=0,full=0;',
        '    do {',f'        int accepted=block_{index}(&local);',
        '        total+=local.completed;if(accepted)full++;',
        '        if(!accepted || !local.completed || local.ip!=start)break;',
        f'    }} while({count}<=budget-total);'])
    lines.extend(f'    out->reg[{i}]=local.reg[{i}];' for i in sorted(changed_registers))
    if changes_flags:lines.append('    out->flags=local.flags;')
    lines.extend(['    out->ip=local.ip;out->completed=total;*blocks=full;return total;','}'])
    return '\n'.join(lines)

def array(name,data):
    return f'static const uint8_t {name}[]={{'+(','.join(str(v) for v in data) or '0')+'};'

def synthetic_input(block):
    # Explicit authored memory, retaining the observed instruction stream.
    # Restrict dynamic loads to pointers loaded from fixed RBP/RSP slots.
    # This does not reconstruct original game state or skip its execution.
    if any(o['kind']==0 for o in block['operations'][:-1]):raise ValueError('Unimplemented CPU instruction')
    block=dict(block,syntheticMemoryInputs=True);data=bytearray((i*71+19)&255 for i in range(4096))
    base=block['gpr'][5]&~4095;slots=[];loaded={};sources={}
    for op in block['operations']:
        if op['kind']==1 and op['opcode']==0x8b and op['width']==8 and not op['registerOperand'] and op['base'] in(4,5) and op['index']==-1:
            loaded[op['reg']]=block['gpr'][op['base']]+op['displacement']-base
            sources[op['reg']]=(op['base'],op['displacement'])
        if op['kind'] and not op['registerOperand'] and op['base'] not in(4,5):
            if op['base'] not in loaded or op['index']<0:raise ValueError('Unsupported synthetic dynamic pointer')
            slot=loaded[op['base']]
            if not 0<=slot<=4088:raise ValueError('Synthetic pointer slot outside bounded stack')
            if slot not in slots:slots.append(slot)
    if not slots or len(slots)>4:raise ValueError('Bounded pointer table required')
    aux=block['gpr'][1]
    if not aux or abs(aux-base)<8192:raise ValueError('Distinct observed pointer region required')
    for slot in slots:data[slot:slot+8]=aux.to_bytes(8,'little')
    block.update(dataAddress=base,data=data.hex(),auxAddress=aux,
                 auxData=bytes((i*29+17)&255 for i in range(16)).hex(),pointerSlots=slots,
                 pointerSources=[next(sources[r] for r in loaded if loaded[r]==slot) for slot in slots])
    return block

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--profile',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--maximum-blocks',type=int,default=8)
    p.add_argument('--synthetic-stack',action='store_true',help='Use explicit authored bounded stack/table memory for observed dynamic integer blocks; not captured game state.')
    p.add_argument('--process-id',type=int,default=0)
    args=p.parse_args()
    if not 1<=args.maximum_blocks<=16:raise ValueError('Bounded block count required')
    if args.output.exists():raise ValueError('Use a fresh output directory')
    profile=json.loads(args.profile.read_text());blocks=[]
    for process in profile['processes']:
        if args.process_id and process['processID']!=args.process_id:continue
        if not process.get('profile'):continue
        for block in process['profile']['blocks']:
            if block['replayable'] or args.synthetic_stack:blocks.append(dict(block,processID=process['processID']))
    blocks.sort(key=lambda b:(b['sampleEstimate']-b['sampleError'])*len(b['operations']),reverse=True)
    selected=[];rejected=[];functions=[]
    for block in blocks:
        try:
            if not block['replayable']:block=synthetic_input(block)
            compiled=compile_block(block,len(selected))
        except ValueError as e:rejected.append({'address':block['address'],'reason':str(e)});continue
        selected.append(block);functions.append(compiled)
        if len(selected)==args.maximum_blocks:break
    if not selected:raise ValueError('No observed blocks safely meet the compilation subset')
    args.output.mkdir(parents=True)
    sources=[HELPERS];records=[]
    for i,block in enumerate(selected):
        code,data=bytes.fromhex(block['code']),bytes.fromhex(block['data'])
        if len(data)>4096 or len(block['gpr'])!=16:raise ValueError('Bounded representative input required')
        aux=bytes.fromhex(block.get('auxData',''))
        sources.extend([array('code_'+str(i),code),array('data_'+str(i),data),array('aux_'+str(i),aux),functions[i]])
        regs='{'+','.join(constant(v) for v in block['gpr'])+'}'
        records.append('{'+','.join([constant(block['address']),regs,constant(block['dataAddress']),
            constant(block['sampleEstimate']-block['sampleError']),str(block['flags']),str(len(block['operations'])),
            str(len(code)),str(len(data)),f'code_{i}',f'data_{i}',f'block_{i}',
            constant(block.get('auxAddress',0)),str(len(aux)),str(len(block.get('pointerSlots',[]))),f'aux_{i}',
            '{'+','.join(str(v) for v in block.get('pointerSlots',[])+[0]*(4-len(block.get('pointerSlots',[]))))+'}',
            '{'+','.join(str(v[0]) for v in block.get('pointerSources',[])+[(0,0)]*(4-len(block.get('pointerSources',[]))))+'}',
            '{'+','.join(str(v[1]) for v in block.get('pointerSources',[])+[(0,0)]*(4-len(block.get('pointerSources',[]))))+'}',
            f'batch_{i}'])+'}')
    sources.extend(['const PCAotReplayBlock pc_aot_replay_blocks[]={'+',\n'.join(records)+'};',
                    f'const size_t pc_aot_replay_count={len(records)};'])
    generated=args.output/'compiled-blocks.c'
    # Subsets legitimately leave some shared inline helpers unused.
    generated.write_text('\n'.join(sources).replace('static inline ','static inline __attribute__((unused)) ')+'\n')
    result={'scope':'Build-time compiled isolated CPU block replays; not live GTA integration',
        'generatorSHA256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'profileSHA256':hashlib.sha256(args.profile.read_bytes()).hexdigest(),
        'generatedSourceSHA256':hashlib.sha256(generated.read_bytes()).hexdigest(),
        'selectedBlocks':selected,'rejectedBlocks':rejected,'runtimeCodeGeneration':False,
        'gameFilesModified':False,'standaloneGta60SecondsQualified':False}
    (args.output/'selection.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'selectedBlocks':len(selected),'scope':result['scope']}))

if __name__=='__main__':main()
