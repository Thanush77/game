#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Specialize the pinned QuakeC-v6 execution semantics into native C on Mac.

This is a title-specific source adapter, not a Windows binary translator.
Generated blocks preserve the upstream operation bodies, call/local stacks,
runaway/error checks and dynamic game state. No game action is pre-recorded.
"""
import hashlib
import json
from pathlib import Path
import re
import struct


def read_pak_member(path, wanted, limit=1048576):
    with Path(path).open('rb') as f:
        size=Path(path).stat().st_size
        if not 12<=size<=512*1024*1024:raise ValueError('PAK size bound')
        magic,offset,length=struct.unpack('<4sii',f.read(12))
        if magic!=b'PACK' or offset<12 or length<0 or length%64 or length>8192*64 or offset+length>size:raise ValueError('PAK directory contract')
        f.seek(offset);directory=f.read(length);found=None;seen=set()
        for at in range(0,length,64):
            name,start,count=struct.unpack_from('<56sii',directory,at)
            name=name.split(b'\0',1)[0].decode('ascii')
            if not name or name.startswith('/') or '\\' in name or any(p in ('','.','..') for p in name.split('/')) or name in seen:raise ValueError('PAK path/duplicate')
            seen.add(name)
            if start<12 or count<0 or start+count>size or (start<offset+length and offset<start+count):raise ValueError('PAK member bounds')
            if name==wanted:
                if count>limit:raise ValueError('PAK member limit')
                found=(start,count)
        if found is None:raise ValueError('Required PAK member missing')
        f.seek(found[0]);data=f.read(found[1])
        if len(data)!=found[1]:raise ValueError('Short PAK read')
        return data


def program(data, names):
    if not 60<=len(data)<=1048576:raise ValueError('QuakeC program size')
    h=struct.unpack_from('<15i',data)
    if h[0]!=6 or h[1]!=5927 or not 1<=h[3]<=65536 or not 28<=h[13]<=32768:raise ValueError('QuakeC v6/header profile')
    ranges=[]
    for oi,ni,width in [(2,3,8),(4,5,8),(6,7,8),(8,9,36),(10,11,1),(12,13,4)]:
        off,count=h[oi],h[ni]
        if off<60 or count<0 or off+count*width>len(data):raise ValueError('QuakeC section bounds')
        end=off+count*width
        if any(off<b and a<end for a,b in ranges):raise ValueError('Overlapping QuakeC sections')
        ranges.append((off,end))
    result=[]
    for i in range(h[3]):
        op,a,b,c=struct.unpack_from('<Hhhh',data,h[2]+8*i)
        if op>=len(names):raise ValueError('Unsupported QuakeC opcode '+str(op))
        name=names[op]
        if name in ('OP_IF','OP_IFNOT') and not 0<=i+b<h[3]:raise ValueError('QuakeC conditional target')
        if name=='OP_GOTO' and not 0<=i+a<h[3]:raise ValueError('QuakeC jump target')
        result.append((op,a,b,c))
    return h,result


def generate(pak,source,output):
    source=Path(source);output=Path(output)
    compiler=(source/'common/pr_comp.h').read_text()
    enum=compiler[compiler.index('    OP_DONE,'):compiler.index('    OP_NUMOPS')]
    names=re.findall(r'\bOP_[A-Z0-9_]+\b',enum)
    if len(names)!=66 or len(set(names))!=66:raise ValueError('Pinned opcode enumeration mismatch')
    data=read_pak_member(pak,'progs.dat');header,statements=program(data,names)
    original=(source/'common/pr_exec.c').read_text()
    start=original.index('void\nPR_ExecuteProgram(func_t fnum)')
    end=original.index('\n/*----------------------*/',start)
    function=original[start:end]
    dispatch=function.index('\tswitch (st->op) {')
    fallback=function.index('\tdefault:',dispatch)
    switch=function[dispatch:fallback]
    labels=list(re.finditer(r'(?m)^\tcase (OP_[A-Z0-9_]+):[^\n]*\n',switch))
    bodies={};pending=[]
    for i,label in enumerate(labels):
        pending.append(label.group(1))
        body=switch[label.end():labels[i+1].start() if i+1<len(labels) else len(switch)]
        if body.strip():
            for name in pending:bodies[name]=body
            pending=[]
    if pending or set(bodies)!=set(names):raise ValueError('Pinned opcode implementation mismatch')
    blocks=['/* Generated from unchanged GPL-2.0-or-later operation bodies. */\n',
            'unsigned long long jn_qc_native_statement_count;\n']
    block_names=[]
    for base in range(0,len(statements),128):
        name='jn_qc_block_'+str(base//128);block_names.append(name)
        blocks.append('static int '+name+'(int *pc, int exitdepth) {\n'
                      'int s=*pc, i; eval_t *a, *b, *c, *ptr; edict_t *ed; dfunction_t *newf;\nswitch(s) {\n')
        for n in range(base,min(base+128,len(statements))):
            op,oa,ob,oc=statements[n];body=bodies[names[op]]
            # Branch displacements are signed operands, not addresses into
            # globals. Form only the global pointers actually used by this op.
            prologue=''
            for operand,value in [('a',oa),('b',ob),('c',oc)]:
                if re.search(r'\b'+operand+r'->',body):
                    if not 0<=value<header[13]:raise ValueError('QuakeC global operand bounds')
                    prologue+=operand+'=(eval_t *)&pr_globals['+str(value)+'];\n'
            for token,value in [('op',op),('a',oa),('b',ob),('c',oc)]:body=body.replace('st->'+token,'('+str(value)+')')
            body=body.replace('return;','return 1;')
            blocks.append('case '+str(n)+': {\n'+prologue+body+'}\n')
        blocks.append('default: PR_RunError("Baked statement dispatch out of range");\n}\n*pc=s; return 0;\n}\n')
    blocks.append('static int (*const jn_qc_blocks[])(int *, int)={'+','.join(block_names)+'};\n')
    native=''.join(blocks)
    (output/'jsnow_qc_baked.inc').write_text(native)
    before=function[:function.index('\tst = &pr_statements[s];')]
    before=before.replace('    dstatement_t *st;\n','')
    accounting=function[function.index('\tif (!--runaway)'):dispatch]
    baked=original[:start]+'#include "jsnow_qc_baked.inc"\n'+before+accounting+\
        '\tjn_qc_native_statement_count++;\n\tif (jn_qc_blocks[(unsigned)s/128](&s,exitdepth)) return;\n    }\n}\n'+original[end:]
    loader=(source/'common/pr_edict.c').read_text()
    expected=hashlib.sha256(data).digest()
    check='''#include <CommonCrypto/CommonDigest.h>
#include <stdint.h>
unsigned jn_qc_verified_program_loads;
int jn_qc_program_matches(const void *data, size_t size) {
    static const unsigned char expected[32]={EXPECTED};
    unsigned char digest[32];
    if (!data || size!=PROGRAM_SIZE) return 0;
    CC_SHA256(data,(CC_LONG)size,digest);
    return !memcmp(digest,expected,32);
}
'''.replace('EXPECTED',','.join(str(x) for x in expected)).replace('PROGRAM_SIZE',str(len(data)))
    # Includes in the original loader provide size_t/memcmp. Keep its license
    # and declarations intact before appending the generated helper.
    anchor='void\nPR_LoadProgs(void)'
    at=loader.index(anchor);loader=loader[:at]+check+'\n'+loader[at:]
    anchor='   Con_DPrintf("Programs occupy %iK.\\n", com_filesize / 1024);'
    if loader.count(anchor)!=1:raise ValueError('Pinned program load boundary mismatch')
    loader=loader.replace(anchor,
        '   if (!jn_qc_program_matches(progs,(size_t)com_filesize))\n'
        '      Sys_Error("Baked gameplay program does not match original content");\n'
        '   jn_qc_verified_program_loads++;\n'+anchor)
    metadata={'version':1,'recipe':'quakec6-static-native-blocks-v1','originalProgramSHA256':expected.hex(),
              'originalProgramBytes':len(data),'statementCount':len(statements),'functionCount':header[9],
              'globalCount':header[13],'nativeBlockCount':len(block_names),
              'runtimeOpcodeDecoding':False,'runtimeCodeGeneration':False,
              'originalControlFlowAndMutableState':True,'phase0Complete':False}
    (output/'gameplay-bake.json').write_text(json.dumps(metadata,indent=2)+'\n')
    (output/'original-progs.dat').write_bytes(data)
    return {'pr_exec.c':baked,'pr_edict.c':loader},metadata
