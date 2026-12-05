/* Controlled memory experiment. No game, shader, renderer or fake frames.
 * Each mode must run in a fresh WK document/process for a fair comparison.
 * Logical lengths/weak reachability never stand in for OS physical footprint.
 */
(function(root){
 'use strict';
 const page=65536,targets=[183894016,672530432,949813248,1218707456,1399062528];
 async function run({mode='nonshared',scale=1,onProgress=()=>{},pauseMs=250}={}) {
  if(!['nonshared','shared'].includes(mode)||![1,16,256].includes(scale)||
     typeof onProgress!=='function'||!Number.isInteger(pauseMs)||pauseMs<0||pauseMs>2000)throw Error('Invalid growth experiment');
  const E=root.PCX64Wasm,started=performance.now(),report={schemaVersion:1,mode,scale,
    scope:'Observed GTA allocation lengths; authored memory workload only',
    status:'running',checks:0,failures:[],physicalIPhoneTested:false,gtaTested:false,
    sharedArrayBufferExposed:typeof SharedArrayBuffer==='function',crossOriginIsolated:root.crossOriginIsolated===true,
    processFootprintBytes:null,growthCopyObserved:null,physicalReclamationProven:false,snapshots:[]},
    diagnostics=new E.MemoryDiagnostics(),sleep=()=>new Promise(resolve=>setTimeout(resolve,pauseMs)),
    check=(ok,message)=>{report.checks++;if(!ok)throw Error(message);},
    snapshot=phase=>{const value={phase,elapsedMs:performance.now()-started,diagnostics:diagnostics.snapshot()};
      report.snapshots.push(value);onProgress(value);};
  let memory=null,id,liveLauncher=null,bootstrap=null;
  try{
    if(mode==='shared'&&(!report.sharedArrayBufferExposed||!report.crossOriginIsolated)){
      report.status='unsupported';report.reason='Shared memory unavailable in this document; production unchanged';return report;
    }
    // Model the root/launcher/child lifecycle with distinct instances. The
    // retired root is weakly observed, never retained by diagnostic records.
    const descriptor={initial:2,maximum:24576,...(mode==='shared'?{shared:true}:{})};
    bootstrap=new WebAssembly.Memory(descriptor);
    const rootId=diagnostics.created(bootstrap,24576,'retired-bootstrap');
    const grow=(memory,id,bytes,owner)=>{
      const old=memory.buffer.byteLength,delta=Math.max(0,Math.ceil((bytes-old)/page)),event=diagnostics.beginGrow(id,owner,old,delta);
      snapshot('before growth: '+owner); // reaches native before the sync call
      try{memory.grow(delta);diagnostics.endGrow(event,memory.buffer.byteLength);}
      catch(error){diagnostics.endGrow(event,memory.buffer.byteLength,error);throw error;}
      return old;
    };
    grow(bootstrap,rootId,Math.ceil(181862400/scale/page)*page,'retired-bootstrap');
    diagnostics.retired(rootId);bootstrap=null;snapshot('bootstrap references released');await sleep();
    liveLauncher=new WebAssembly.Memory(descriptor);
    const launcherId=diagnostics.created(liveLauncher,24576,'live-launcher');
    grow(liveLauncher,launcherId,Math.ceil(15794176/scale/page)*page,'live-launcher');
    memory=new WebAssembly.Memory(descriptor);id=diagnostics.created(memory,24576,'game-allocation-model');
    let previousBytes=memory.buffer.byteLength,previousLast=0;
    for(const target of targets){
      const bytes=Math.max(2*page,Math.ceil(target/scale/page)*page);
      await sleep();grow(memory,id,bytes,'game-allocation-model');
      // Sample each 4 KiB guest page so the experiment includes touched RAM,
      // not just a large untouched virtual address range.
      let view=new Uint8Array(memory.buffer);
      if(previousLast)check(view[previousBytes-1]===previousLast,'Existing last byte survives growth');
      for(let offset=previousBytes;offset<view.length;offset+=4096)check(view[offset]===0,'New pages are zero initialized');
      for(let offset=0;offset<view.length;offset+=4096)view[offset]=0x5a;
      previousBytes=view.length;previousLast=(target%251)+1;view[view.length-1]=previousLast;view=null;
      snapshot('after growth and page touch');await sleep();
    }
    snapshot('all observed allocation lengths completed');
    check(new Uint8Array(liveLauncher.buffer)[0]===0,'Independent launcher retains its own backing');
    diagnostics.retired(id);memory=null;diagnostics.retired(launcherId);liveLauncher=null;
    snapshot('all strong memory references released');await sleep();await sleep();snapshot('after release observation');
    report.status='completed';
  }catch(error){report.status='failed';report.failures.push(String(error));}
  finally{bootstrap=null;liveLauncher=null;memory=null;report.elapsedMs=performance.now()-started;report.diagnostics=diagnostics.snapshot();}
  return report;
 }
 root.PCMemoryGrowthProbe={run};
 if(typeof module==='object'&&module.exports)module.exports=root.PCMemoryGrowthProbe;
})(globalThis);
