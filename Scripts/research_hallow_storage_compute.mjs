#!/usr/bin/env node
// Research parameter sweep; not an AAA game, Telegram executor or FPS result.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {resolve,join} from 'node:path';
import {execFileSync} from 'node:child_process';
import {dependencyPlan,ShaderMemo} from '../CloudGaming/computeResearch/shader_reuse.mjs';

const root = fileURLToPath(new URL('../',import.meta.url));
const base = join(root,'Reports/local/webkit-memory-20261014/game 2');
const pc = join(base,'halo-pc-runtime-20261027');
const out = resolve(process.argv[2] || (()=>{throw Error('new output directory required');})());
mkdirSync(out,{recursive:false});
const save = (name,value)=>writeFileSync(join(out,name),JSON.stringify(value,null,2)+'\n');
const sha = path=>createHash('sha256').update(readFileSync(path)).digest('hex');
const files = [fileURLToPath(import.meta.url),join(root,'CloudGaming/computeResearch/shader_reuse.mjs'),
  ...['runtime/dxbc.js','runtime/opcodes.js','load_game_shaders.mjs','shader-inventory.json','execution-vectors.json',
      'execution-results.json','reference.cpp','reference','reference-build.json'].map(p=>join(pc,p)),
  join(base,'halo-os/tgcloud/lib/vm.js')];
const before = Object.fromEntries(files.map(p=>[p,sha(p)]));
const report = {schema:'hallow.storage-compute-research/1',status:'INCOMPLETE',startedUTC:new Date().toISOString(),
  sourceSHA256:before,executionLocation:'local development Mac',telegramContacted:false,
  gameExecuted:false,telegramCPUOrGPUExecution:false,phoneUsed:false,game120FPSMeasured:false,phoneBudgetMeasured:false,
  scope:'original GTA embedded shader subset with synthetic bindings; authored integer VM control; no gameplay trace'};
try {
  const {loadGameShaders} = await import(pathToFileURL(join(pc,'load_game_shaders.mjs')));
  const {executeShader,floatBits} = await import(pathToFileURL(join(pc,'runtime/dxbc.js')));
  const vm = await import(pathToFileURL(join(base,'halo-os/tgcloud/lib/vm.js')));
  const all = loadGameShaders(), admitted = all.filter(s=>s.program.executable);
  const build = JSON.parse(readFileSync(join(pc,'reference-build.json')));
  assert.equal(sha(join(pc,'reference')),build.sha256.reference);
  assert.equal(sha(join(pc,'reference.cpp')),build.sha256['reference.cpp']);
  const original = JSON.parse(readFileSync(join(pc,'execution-vectors.json')));
  const old = JSON.parse(readFileSync(join(pc,'execution-results.json')));
  assert.equal(sha(join(pc,'execution-vectors.json')),old.executionVectorsSHA256);
  const flatten = result=>Uint32Array.from([...result.outputs[0],...(result.outputs[1]??[0,0,0,0])]);
  const bindings = c=>({inputs:{0:Uint32Array.of(c.vertex,0,0,0)},constants:{0:Uint32Array.from(c.cb)}});
  const plans = new Map(admitted.map(s=>[s.index,dependencyPlan(s.program)]));
  let guardChecks = 0, originalCases = 0, mutationChecks = 0;
  function rejects(fn) { assert.throws(fn); guardChecks++; }
  for (const s of all.filter(s=>!s.program.executable)) rejects(()=>dependencyPlan(s.program));
  for (const c of original.cases) {
    const actual = flatten(executeShader(all[c.shader].program,bindings(c)));
    assert.deepEqual(Array.from(actual),original.outputs[originalCases].raw); originalCases++;
  }
  const fieldID = f=>`${f.file}:${f.slot}:${f.index}`;
  const descriptions = [];
  for (const s of admitted) {
    const plan = plans.get(s.index), c = original.cases.find(c=>c.shader===s.index);
    const ctx = bindings(c), key = plan.key(ctx), value = flatten(executeShader(s.program,ctx));
    const used = new Set(plan.fields.map(fieldID));
    descriptions.push({shader:s.index,stage:s.program.stage,shaderSHA256:s.record.sha256,
      dependencyWords:plan.fields.length,fullSuppliedWords:28,fields:plan.fields});
    for (const file of ['inputs','constants']) for (let i=0;i<ctx[file][0].length;i++) {
      const changed = bindings(c); changed[file][0][i] ^= 0x00800000;
      // A changed vertex ID can leave the valid indexed-geometry domain.
      if (file==='inputs' && i===0) changed.inputs[0][0]=(c.vertex+1)%36;
      const nextKey = plan.key(changed);
      if (used.has(`${file}:0:${i}`)) assert.notEqual(nextKey,key);
      else { assert.equal(nextKey,key); assert.deepEqual(flatten(executeShader(s.program,changed)),value); }
      mutationChecks++;
    }
    const memo = new ShaderMemo(plan,2), missing = memo.lookup(ctx);
    assert.equal(missing.kind,'miss'); assert.equal(memo.admit(missing.ticket,ctx,value),true);
    const hit = memo.lookup(ctx); assert.equal(hit.kind,'hit'); hit.output[0]^=1;
    assert.deepEqual(memo.lookup(ctx).output,value); guardChecks++;
    assert.equal(memo.admit(missing.ticket,ctx,value),false); guardChecks++;
    const pending = memo.lookup(bindings({...c,vertex:(c.vertex+3)%36}));
    if (pending.kind==='miss') { memo.reset(); assert.equal(memo.admit(pending.ticket,ctx,value),false); guardChecks++; }
  }
  const pixelPlan = plans.get(20), pixelCase = original.cases.find(c=>c.shader===20), ctx = bindings(pixelCase);
  const memo = new ShaderMemo(pixelPlan,4), ticket = memo.lookup(ctx).ticket;
  const output = flatten(executeShader(all[20].program,ctx));
  ctx.constants[0][16] ^= 1;
  assert.equal(memo.admit(ticket,ctx,output),false); guardChecks++;
  rejects(()=>pixelPlan.key({inputs:{},constants:{0:new Uint32Array(19)}}));
  rejects(()=>pixelPlan.key({inputs:{},constants:{0:new Uint32Array(new SharedArrayBuffer(96))}}));
  const other = new ShaderMemo(pixelPlan,4); assert.equal(other.admit({},ctx,output),false); guardChecks++;
  const actualMissing = other.lookup(ctx); assert.equal(actualMissing.kind,'miss');
  assert.equal('output' in actualMissing,false); guardChecks++;
  // Negative control: omitting a used color component gives the same bad key
  // for two observably different original shader outputs.
  const left=bindings(pixelCase),right=bindings(pixelCase);right.constants[0][16]^=0x00800000;
  const badFields=pixelPlan.fields.filter(f=>!(f.file==='constants'&&f.index===16));
  const badKey=x=>JSON.stringify(badFields.map(f=>x[f.file][f.slot][f.index]));
  assert.equal(badKey(left),badKey(right));
  assert.notDeepEqual(flatten(executeShader(all[20].program,left)),flatten(executeShader(all[20].program,right)));
  guardChecks++;
  report.controls={originalRecordedCases:originalCases,dependencyMutationChecks:mutationChecks,guardChecks,
    missingDependencyNegativeControlDetected:true,unsupportedProgramsRejected:all.length-admitted.length};
  save('shader-dependencies.json',descriptions);

  const random = seed=>()=>{seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5;return seed>>>0;};
  const policies=['full','dependencies'],capacities=[0,1,2,4,8,16,32,64];
  const patterns=['constant','unused-churn','used-churn','all-churn','original-vectors'];
  const datasets=[];
  for(const s of admitted) for(const pattern of patterns) for(const seed of [1,2,3,4]) {
    const candidates=original.cases.filter(c=>c.shader===s.index),plan=plans.get(s.index),rng=random(seed);
    const used=new Set(plan.fields.map(fieldID));
    const mutable=plan.fields.find(f=>f.file==='constants')??plan.fields[0];
    const rows=[];
    for(let t=0;t<128;t++) {
      const source=pattern==='original-vectors'?candidates[t%candidates.length]:candidates[seed%candidates.length];
      const c={...source,cb:[...source.cb]};
      if(pattern==='unused-churn'||pattern==='all-churn') {
        for(let i=0;i<24;i++) if(pattern==='all-churn'||!used.has(`constants:0:${i}`)) c.cb[i]=floatBits(((rng()%257)-128)/64);
        if(pattern==='all-churn'||!used.has('inputs:0:0')) c.vertex=(t+seed)%36;
      }
      if(pattern==='used-churn') {
        if(mutable.file==='inputs')c.vertex=(t+seed)%36;
        else c.cb[mutable.index]=floatBits((t+seed)/64);
      }
      const context=bindings(c),actual=flatten(executeShader(s.program,context));
      rows.push({c,context,actual});
    }
    datasets.push({shader:s.index,pattern,seed,rows});
  }
  const inputs=Buffer.alloc(datasets.length*128*26*4);let n=0;
  for(const d of datasets) for(const {c} of d.rows) for(const value of [c.kind,c.vertex,...c.cb])inputs.writeUInt32LE(value>>>0,(n++)*4);
  const native=execFileSync(join(pc,'reference'),[],{input:inputs,timeout:60000,maxBuffer:16*1024*1024});
  assert.equal(native.length,datasets.length*128*32);
  let nativeCases=0,nativeLanes=0;
  for(const d of datasets)for(const row of d.rows){
    for(let lane=0;lane<(row.c.kind===0?6:4);lane++) {
      assert.equal(row.actual[lane],native.readUInt32LE(nativeCases*32+lane*4),`native ${nativeCases}:${lane}`);nativeLanes++;
    }nativeCases++;
  }
  writeFileSync(join(out,'native-input.bin'),inputs);writeFileSync(join(out,'native-output.bin'),native);
  const configurations=[];let comparisons=0;
  for(const d of datasets)for(const policy of policies)for(const capacity of capacities){
    const cache=new ShaderMemo(plans.get(d.shader),capacity,policy);let filled=0;
    for(const row of d.rows){
      const found=cache.lookup(row.context);
      if(found.kind==='hit')assert.deepEqual(found.output,row.actual);
      else {if(cache.admit(found.ticket,row.context,row.actual))filled++;}
      comparisons++;
    }
    configurations.push({shader:d.shader,pattern:d.pattern,seed:d.seed,policy,capacity,
      steps:d.rows.length,hits:cache.hits,misses:cache.misses,entries:cache.entries,filled,
      missWouldRequireOriginalExecutor:true});
  }
  save('shader-configurations.json',configurations);
  report.shaderSweep={configurations:configurations.length,lookupsCompared:comparisons,
    syntheticOriginalShaderCases:nativeCases,nativeLaneComparisons:nativeLanes,
    nativeInputSHA256:createHash('sha256').update(inputs).digest('hex'),
    nativeOutputSHA256:createHash('sha256').update(native).digest('hex'),
    admittedContainers:admitted.length,uniqueAdmittedShaders:new Set(admitted.map(s=>s.record.sha256)).size,
    gameTrace:false,serverExecution:false};
  console.log(JSON.stringify({stage:'shader sweep complete',...report.shaderSweep}));

  // State-block coverage experiment on the existing original authored VM,
  // not GTA and not a claimed general-game simulation.
  const stateKey=s=>JSON.stringify([s.tick,s.x,s.y,s.heading,s.camYaw,s.speed,s.mode,s.hash]);
  const motionKey=s=>JSON.stringify([s.x,s.y,s.heading,s.speed,s.mode]);
  const world={solids:[8000,-2000,8500,2000,-8000,-2000,-7500,2000]};
  const trees=[];
  for(const mode of [vm.MODE_FOOT,vm.MODE_CAR])for(const alphabet of [[0,1,2],[0,1,5,9],[0,1,2,4,8,5,9,32]]){
    let start=vm.initialState({mode});for(let i=0;i<20;i++)start=vm.step(start,1,world);
    let frontier=new Map([[stateKey(start),start]]),total=1;const levels=[];let truncated=false;
    for(let depth=1;depth<=23;depth++){
      const next=new Map();let edges=0,complete=true;
      outer:for(const state of frontier.values())for(const input of alphabet){
        const successor=vm.step(state,input,world);next.set(stateKey(successor),successor);edges++;
        if(next.size>=10000){complete=false;break outer;}
      }
      total+=next.size;levels.push({depth,uniqueStates:next.size,edgesExamined:edges,completeLevel:complete});
      if(!complete){truncated=true;break;}frontier=next;
    }
    trees.push({mode,alphabet,horizonTicksRequested:23,tickHz:vm.TICK_HZ,stateLimitPerLevel:10000,
      materializedStates:total,truncated,levels});
  }
  save('branch-coverage.json',trees);
  const stateConfigs=[];
  for(const mode of [vm.MODE_FOOT,vm.MODE_CAR])for(const pattern of ['idle','held','alternating','random','camera-only'])for(const seed of [1,2,3,4]){
    const rng=random(seed);let truth=vm.initialState({mode});const rows=[];
    for(let t=0;t<256;t++){
      const input=pattern==='idle'?0:pattern==='held'?1:pattern==='alternating'?(t%32<16?1:2):pattern==='camera-only'?(t%2?64:128):[0,1,2,4,8,5,9,32][rng()%8];
      const result=vm.step(truth,input,world);rows.push({state:truth,input,result});truth=result;
    }
    for(const policy of ['complete-state','motion-factored'])for(const capacity of capacities){
      const cache=new Map();let hits=0,misses=0,localRepairs=0;
      for(const row of rows){
        const key=JSON.stringify([row.input,policy==='complete-state'?stateKey(row.state):motionKey(row.state)]);
        let result=cache.get(key);
        if(result){hits++;cache.delete(key);cache.set(key,result);result={...result};
          if(policy==='motion-factored'){result.tick=row.state.tick+1;result.hash=vm.stateHash(result);localRepairs++;}
          assert.deepEqual(result,row.result);
        }else{misses++;if(capacity){cache.set(key,{...row.result});while(cache.size>capacity)cache.delete(cache.keys().next().value);}}
      }
      stateConfigs.push({mode,pattern,seed,policy,capacity,steps:rows.length,hits,misses,
        localClockAndHashRepairs:localRepairs,gameTrace:false,unseenStateNeedsExecutor:true});
    }
  }
  save('state-configurations.json',stateConfigs);
  report.stateSweep={scope:'authored deterministic 60Hz VM; not GTA',configurations:stateConfigs.length,
    trees:trees.length,treesTruncated:trees.filter(t=>t.truncated).length,
    factoredHitsRequireLocalClockAndHashWork:true};
  report.totalConfigurations=configurations.length+stateConfigs.length;
  assert.ok(report.totalConfigurations>=1000);
  for(const [path,hash]of Object.entries(before))assert.equal(sha(path),hash,`changed source ${path}`);
  report.originalSourcesUnchanged=true;report.status='PASS_LOCAL_COMPONENT_RESEARCH_ONLY';
}finally{
  report.completedUTC=new Date().toISOString();save('receipt.json',report);
}
console.log(JSON.stringify({status:report.status,configurations:report.totalConfigurations,
  controls:report.controls,stateSweep:report.stateSweep,game120FPSMeasured:false}));
