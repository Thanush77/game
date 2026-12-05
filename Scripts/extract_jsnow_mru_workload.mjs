#!/usr/bin/env node
// Read-only extraction of one exact integer region, not an entire game launch.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';
const root=fileURLToPath(new URL('../',import.meta.url));
const previous=join(root,'Reports/local/webkit-memory-20261014/game 2/halo-pc-runtime-20261027');
const output=resolve(process.argv[2]);mkdirSync(output,{recursive:false,mode:0o700});
const hash=b=>createHash('sha256').update(b).digest('hex');
const files=[fileURLToPath(import.meta.url),join(previous,'load_game_shaders.mjs'),
 join(previous,'runtime/dxbc.js'),join(previous,'runtime/opcodes.js'),join(previous,'shader-inventory.json'),
 join(root,'Reports/local/gta-readiness/GTA5.exe')];
const before=Object.fromEntries(files.map(p=>[p,hash(readFileSync(p))]));
const {loadGameShaders}=await import(pathToFileURL(join(previous,'load_game_shaders.mjs')));
const shader=loadGameShaders()[0],program=shader.program;
assert.equal(shader.record.sha256,'921c011e545d5c1ba45dd4edac8e39463041be97fea3eaeeee6cb1089e8137a5');
assert.equal(hash(shader.bytes),shader.record.sha256);assert.equal(program.executable,true);
const first=program.instructions.findIndex(i=>i.offset===74),a=program.instructions[first],b=program.instructions[first+1];
assert.equal(a.name,'udiv');assert.equal(a.length,8);assert.equal(b.offset,82);assert.equal(b.name,'ishl');assert.equal(b.length,7);
for(const ins of [a,b]){assert.equal(ins.saturate,false);assert.deepEqual(ins.extensions,[]);assert.deepEqual(ins.data,[]);}
function reg(o,type,index,selection,mask,swizzle){
 assert.equal(o.type,type);assert.equal(o.modifier,0);assert.equal(o.components,2);
 assert.equal(o.selection,selection);if(mask!==null)assert.equal(o.mask,mask);
 assert.deepEqual(o.indices,[{representation:0,immediate:index,relative:null}]);
 if(swizzle)assert.deepEqual(o.swizzle,swizzle);
}
function literal(o,n){assert.equal(o.type,4);assert.equal(o.components,1);assert.equal(o.modifier,0);
 assert.deepEqual(o.indices,[]);assert.deepEqual(o.immediate,[n]);}
assert.equal(a.operands[0].type,13);assert.equal(a.operands[0].components,0);assert.deepEqual(a.operands[0].indices,[]);
reg(a.operands[1],0,0,0,1);reg(a.operands[2],1,0,2,null,[0,0,0,0]);literal(a.operands[3],3);
reg(b.operands[0],0,0,0,1);reg(b.operands[1],0,0,2,null,[0,0,0,0]);literal(b.operands[2],1);
const chunk=program.chunks.find(c=>['SHDR','SHEX'].includes(c.tag));
const start=chunk.offset+8+4*a.offset,bytes=shader.bytes.subarray(start,start+4*(a.length+b.length));
assert.equal(bytes.length,60);
for(const [p,h]of Object.entries(before))assert.equal(hash(readFileSync(p)),h,p);
const record={schema:'jsnow.mru-workload/1',profile:'u32-unsigned-remainder-then-left-shift/1',
 origin:'exact arithmetic region from the existing supplied GTA5.exe; not publisher-authenticated provenance',
 shaderSHA256:shader.record.sha256,originalExecutableSHA256:before[files.at(-1)],
 sourceBindings:before,tokenOffsets:[74,82],byteOffsetInShader:start,originalRegionHex:bytes.toString('hex'),
 originalRegionSHA256:hash(bytes),source:'(input_u32 % 3u) << 1u',divisor:3,postShift:1,
 input:'all uint32 values; this is a pure region contract, not permission to index game tables out of bounds',
 output:'r0.x after the two instructions',originalInputsUnchanged:true,
 originalProgramPatched:false,wholeShaderExecuted:false,originalGameExecuted:false,phoneUsed:false};
writeFileSync(join(output,'workload.json'),JSON.stringify(record,null,2)+'\n');
console.log(JSON.stringify({profile:record.profile,shaderSHA256:record.shaderSHA256,tokenOffsets:record.tokenOffsets,source:record.source}));
