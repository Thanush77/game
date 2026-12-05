// Original Wine __wine_dbg_write, with a real bounded diagnostic sink.
// Raw bytes/counts, not an NTSTATUS-success substitute or licensing patch.
'use strict';
const fs=require('fs'),path=require('path'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js');
(async()=>{
 let checks=0;const failures=[],check=(v,m)=>{checks++;if(!v)failures.push(m);};
 for(const useWineGate of [false,true]) {
  const names=['ntdll.dll','kernelbase.dll','kernel32.dll'],modules=names.map(name=>({name,
   bytes:new Uint8Array(fs.readFileSync('PCGameRuntime/Fixtures/jit-free-wine-process/'+name))}));
  modules.push({name:'child-main.exe',bytes:new Uint8Array(fs.readFileSync(path.join(process.argv[2],'child-main.exe')))});
  const p=new P.WindowsProcess({modules,main:'child-main.exe',preinitialized:names,useWineGate}).prepare();
  p.installUnixBridge();const m=p.memory,data=0x79000000n,call=(pointer,length)=>p.procedure(p.resolve('ntdll.dll','__wine_dbg_write'),[pointer,BigInt(length)]);
  m.map(data,8192,3);const bytes=Uint8Array.from([0x48,0x65,0x6c,0x6c,0x6f,0,0xff,0x80,0x0a]);m.writeLoader(data,bytes);
  check(await call(data,bytes.length)===9n,'Original wrapper returns the actual byte count, not zero NTSTATUS');
  let snapshot=p.debugOutputSnapshot();check(snapshot.calls===1&&snapshot.bytes===9&&snapshot.chunks[0].bytes.join(',')===bytes.join(','),
   'Sink owns the complete raw message including NUL/non-UTF8 bytes');
  m.writeLoader(data,new Uint8Array(9).fill(0x33));snapshot.chunks[0].bytes[0]=0;
  check(p.debugOutputSnapshot().chunks[0].bytes[0]===0x48,'Guest changes and diagnostic snapshots cannot mutate saved output');
  check(await call(0n,0)===0n&&await call(0xdeadbeefn,0)===0n,'Zero-byte writes ignore the data pointer');
  check(p.debugOutputSnapshot().calls===3&&p.debugOutputSnapshot().bytes===9,'Empty writes do not invent message bytes');
  m.writeLoader(data,bytes);check(await call(data,(1n<<40n)+9n)===9n,'Original unsigned-int length is 32 bits');
  m.protect(data,1);check(await call(data,9)===9n,'Read-only guest message buffers are accepted');m.protect(data,3);
  for(const [pointer,length] of [[0xdeadbeefn,1],[data+8190n,9],[0xffffffffffffffffn,8]]) {
   const before=p.debugOutputSnapshot();check(await call(pointer,length)===0xffffffffn,'Unreadable input returns the real int -1 failure');
   const after=p.debugOutputSnapshot();check(after.failedCalls===before.failedCalls+1&&after.calls===before.calls&&after.bytes===before.bytes,
    'Failing write does not append partial diagnostic data');
  }
  const large=new Uint8Array(8192);for(let i=0;i<large.length;i++)large[i]=i%251;m.writeLoader(data,large);
  check(await call(data,8192)===4096n,'Bounded stream reports an honest short write');
  check(p.debugOutputSnapshot().chunks.at(-1).bytes.every((v,i)=>v===large[i]),'Short write stores exactly its returned prefix');
  check(await call(data+4096n,4096)===4096n,'Caller can submit the unconsumed suffix');
  check(p.debugOutputSnapshot().chunks.at(-1).bytes.every((v,i)=>v===large[i+4096]),'Second call stores the actual suffix');
  for(let i=0;i<24;i++) {m.writeLoader(data,[i]);check(await call(data,1)===1n,'Independent diagnostic record '+i);}
  snapshot=p.debugOutputSnapshot();check(snapshot.chunks.length===8&&snapshot.retainedBytes===8&&snapshot.droppedChunks>0,
   'Ring inventory is bounded independently of total writes');
  check(snapshot.chunks.map(c=>c.bytes[0]).join(',')==='16,17,18,19,20,21,22,23','Eviction preserves the newest stream bytes in order');
  check(snapshot.maximumChunkBytes===4096&&snapshot.maximumChunks===8,'Maximum retained stream payload is explicitly 32 KiB');
  m.unmap(data);p.close();check(!p.debugOutputSnapshot().retainedBytes&&!m.usage().mappedBytes,'Process close releases every stored payload and guest mapping');
 }
 console.log(JSON.stringify({passed:!failures.length,checks,failures,originalWineExport:true,
  actualDiagnosticSink:true,maximumRetainedBytesPerProcess:32768,gameplayQualified:false}));if(failures.length)process.exitCode=1;
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
