#!/usr/bin/env node
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';
import {dependencyPlan,ShaderMemo} from '../CloudGaming/computeResearch/shader_reuse.mjs';
import {vertexEquivalence,projectedPlan} from '../CloudGaming/computeResearch/shader_equivalence.mjs';
const root=fileURLToPath(new URL('../',import.meta.url));
const pc=join(root,'Reports/local/webkit-memory-20261014/game 2/halo-pc-runtime-20261027');
const previous=resolve(process.argv[2]),out=resolve(process.argv[3]);mkdirSync(out,{recursive:false});
const sha=p=>createHash('sha256').update(readFileSync(p)).digest('hex');
const save=(name,data)=>writeFileSync(join(out,name),JSON.stringify(data,null,2)+'\n');
const files=[fileURLToPath(import.meta.url),join(root,'CloudGaming/computeResearch/shader_reuse.mjs'),
 join(root,'CloudGaming/computeResearch/shader_equivalence.mjs'),...['runtime/dxbc.js','runtime/opcodes.js','load_game_shaders.mjs',
 'shader-inventory.json','execution-vectors.json'].map(p=>join(pc,p)),...['receipt.json','native-input.bin','native-output.bin','shader-configurations.json'].map(p=>join(previous,p))];
const before=Object.fromEntries(files.map(p=>[p,sha(p)]));
const receipt={schema:'hallow.shader-input-equivalence/1',status:'INCOMPLETE',startedUTC:new Date().toISOString(),sourceSHA256:before,
 scope:'local symbolic specialization of original embedded GTA shader subset; not full game or arbitrary graphics',
 telegramContacted:false,gameExecuted:false,telegramCPUOrGPUExecution:false,phoneUsed:false,game120FPSMeasured:false,phoneBudgetMeasured:false};
try{
 const {loadGameShaders}=await import(pathToFileURL(join(pc,'load_game_shaders.mjs')));
 const {executeShader}=await import(pathToFileURL(join(pc,'runtime/dxbc.js')));
 const all=loadGameShaders(),admitted=all.filter(s=>s.program.executable);
 const flatten=r=>Uint32Array.from([...r.outputs[0],...(r.outputs[1]??[0,0,0,0])]);
 const bindings=c=>({inputs:{0:Uint32Array.of(c.vertex,0,0,0)},constants:{0:Uint32Array.from(c.cb)}});
 const plans=new Map(),descriptions=[];let guards=0;
 for(const s of admitted){
  const eq=vertexEquivalence(s.program),plan=projectedPlan(dependencyPlan(s.program),eq);
  plans.set(s.index,{eq,plan});
  descriptions.push({shader:s.index,shaderSHA256:s.record.sha256,kind:eq.kind,domain:eq.domain??null,
   period:eq.period??null,representatives:eq.representatives,mapping:eq.mapping??null,expressionNodes:eq.expressionNodes??0,
   floatingPolicy:'same ordered expression graph; no reassociation or approximate simplification'});
  if(eq.kind==='finite-domain-expression-identity'){
   for(const vertex of [-1,36,0xffffffff]){assert.throws(()=>plan.key(bindings({vertex,cb:Array(24).fill(0)})));guards++;}
  }
 }
 for(const s of all.filter(s=>!s.program.executable)){assert.throws(()=>vertexEquivalence(s.program));guards++;}
 const unsupportedOutputs=structuredClone(admitted[0].program);
 unsupportedOutputs.declarations.outputs[2]={mask:15};Object.freeze(unsupportedOutputs);
 assert.throws(()=>vertexEquivalence(unsupportedOutputs),/UnsupportedOutputRegister/);guards++;
 const original=JSON.parse(readFileSync(join(pc,'execution-vectors.json')));let originalComparisons=0;
 for(const c of original.cases){
  const {eq}=plans.get(c.shader),actual=flatten(executeShader(all[c.shader].program,bindings(c)));
  const representative=eq.kind==='no-vertex-dependency'?c.vertex:eq.normalize(c.vertex);
  const normalized=flatten(executeShader(all[c.shader].program,bindings({...c,vertex:representative})));
  assert.deepEqual(normalized,actual);assert.deepEqual(Array.from(actual),original.outputs[originalComparisons].raw);originalComparisons++;
 }
 const configs=JSON.parse(readFileSync(join(previous,'shader-configurations.json')));
 const datasets=[...new Map(configs.map(r=>[[r.shader,r.pattern,r.seed].join(':'),{shader:r.shader,pattern:r.pattern,seed:r.seed}])).values()];
 const input=readFileSync(join(previous,'native-input.bin')),expected=readFileSync(join(previous,'native-output.bin'));
 const old=JSON.parse(readFileSync(join(previous,'receipt.json')));
 assert.equal(createHash('sha256').update(input).digest('hex'),old.shaderSweep.nativeInputSHA256);
 assert.equal(createHash('sha256').update(expected).digest('hex'),old.shaderSweep.nativeOutputSHA256);
 assert.equal(input.length,datasets.length*128*26*4);assert.equal(expected.length,datasets.length*128*32);
 let index=0,nativeLanes=0;const results=[],timingDatasets=[];
 for(const d of datasets){
  const rows=[];
  for(let t=0;t<128;t++,index++){
   const offset=index*26*4,kind=input.readUInt32LE(offset),vertex=input.readUInt32LE(offset+4);
   const c={kind,vertex,cb:Array.from({length:24},(_,i)=>input.readUInt32LE(offset+8+i*4))};
   const context=bindings(c),{eq}=plans.get(d.shader);
   const representative=eq.kind==='no-vertex-dependency'?vertex:eq.normalize(vertex);
   const result=flatten(executeShader(all[d.shader].program,bindings({...c,vertex:representative})));
   for(let lane=0;lane<(kind===0?6:4);lane++){assert.equal(result[lane],expected.readUInt32LE(index*32+lane*4));nativeLanes++;}
   rows.push({context,result});
  }
  if(d.pattern==='original-vectors'&&d.seed===1)timingDatasets.push({shader:d.shader,rows});
  for(const capacity of [0,1,2,4,8,16,32,64]){
   const cache=new ShaderMemo(plans.get(d.shader).plan,capacity);
   for(const row of rows){const lookup=cache.lookup(row.context);if(lookup.kind==='hit')assert.deepEqual(lookup.output,row.result);else cache.admit(lookup.ticket,row.context,row.result);}
   results.push({...d,policy:'expression-equivalence',capacity,steps:rows.length,hits:cache.hits,misses:cache.misses,
    entries:cache.entries,missWouldRequireOriginalExecutor:true});
  }
 }
 // End-to-end local interpreter/cache loop timings, including key construction
 // and misses. This is NOT GPU service time or game frame time. The decoded
 // shader, bindings and outputs are already in Mac memory for every mode.
 const timed=[];
 function timedRun(dataset,mode,rounds){
  const shader=all[dataset.shader],cache=mode==='original'?null:new ShaderMemo(
   mode==='equivalence'?plans.get(dataset.shader).plan:dependencyPlan(shader.program),64,
   mode==='full'?'full':'dependencies');
  let checksum=0,expectedChecksum=0;
  const begin=process.hrtime.bigint();
  for(let round=0;round<rounds;round++)for(const row of dataset.rows){
   let value;
   if(cache){const lookup=cache.lookup(row.context);if(lookup.kind==='hit')value=lookup.output;
    else{value=flatten(executeShader(shader.program,row.context));cache.admit(lookup.ticket,row.context,value);}}
   else value=flatten(executeShader(shader.program,row.context));
   for(let lane=0;lane<8;lane++){checksum=(Math.imul(checksum,33)^value[lane])>>>0;expectedChecksum=(Math.imul(expectedChecksum,33)^row.result[lane])>>>0;}
  }
  const ms=Number(process.hrtime.bigint()-begin)/1e6;assert.equal(checksum,expectedChecksum);
  return {milliseconds:ms,checksum,invocations:rounds*dataset.rows.length,hits:cache?.hits??0,misses:cache?.misses??rounds*dataset.rows.length};
 }
 for(const dataset of timingDatasets){
  const modes=['original','full','dependencies','equivalence'];
  for(const mode of modes)timedRun(dataset,mode,1); // unrecorded warmup, one pass each
  for(let trial=0;trial<5;trial++){
   const order=[...modes.slice(trial%4),...modes.slice(0,trial%4)];
   for(const mode of order)timed.push({shader:dataset.shader,trial,mode,rounds:3,...timedRun(dataset,mode,3)});
  }
 }
 save('local-loop-timings.json',timed);
 save('equivalence-plans.json',descriptions);save('equivalence-configurations.json',results);
 for(const [p,hash]of Object.entries(before))assert.equal(sha(p),hash,p);
 receipt.status='PASS_LOCAL_SYMBOLIC_EQUIVALENCE_ONLY';receipt.originalSourcesUnchanged=true;
 receipt.results={plans:descriptions.length,originalRecordedCases:originalComparisons,syntheticNativeCases:index,nativeLaneComparisons:nativeLanes,
  configurations:results.length,lookupComparisons:results.reduce((a,r)=>a+r.steps,0),guards,
  localTimingSamples:timed.length,timingScope:'local cached/interpreted shader-call loop including keys/misses/checksums; not GPU or game frames',
  originalVectorsAt64:results.filter(r=>r.pattern==='original-vectors'&&r.capacity===64).map(r=>({shader:r.shader,seed:r.seed,hits:r.hits,steps:r.steps}))};
}finally{receipt.completedUTC=new Date().toISOString();save('receipt.json',receipt);}
console.log(JSON.stringify({status:receipt.status,...receipt.results}));
