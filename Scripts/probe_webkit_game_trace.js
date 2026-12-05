#!/usr/bin/env node
// Read-only observation around the ordinary host startup attempt. No guest
// instruction, register, API result, executable or file content is replaced.
'use strict';
const fs=require('fs'),crypto=require('crypto'),P=require('../PCGameRuntime/WebKitGuestEngine/WindowsProcess.js'),
    Base=P.WindowsProcess,output=process.env.PC_GAME_TRACE_OUTPUT;
if(!output)throw Error('Explicit diagnostic output path required');
const calls=[],sourceSHA256=crypto.createHash('sha256').update(fs.readFileSync(__filename)).digest('hex');let next=0;
P.WindowsProcess=class ObservedProcess extends Base {
 constructor(options){super(options);let original;
  Object.defineProperty(this,'traceDispatch',{configurable:true,get:()=>this.observer,set:fn=>{
    original=fn;const entries=new Map(),pending=new Map();
    for(const [dll,name] of [['kernel32.dll','TlsAlloc'],['kernel32.dll','CreateEventW'],['kernel32.dll','CreateSemaphoreW'],['ntdll.dll','RtlFindClearBitsAndSet'],['win32u.dll','NtGdiOpenDCW']])
      try{entries.set(this.resolve(dll,name),dll+'!'+name);}catch(_){}
    for(const [name,record] of this.modules){const image=record.image;if(image.isDLL&&image.entry)entries.set(image.base+BigInt(image.entry),name+'!entry');}
    this.observer=state=>{if(original)original(state);if(calls.length>=512)return;
      const key=state.rip.toString(16)+':'+state.registers[4].toString(16),returning=pending.get(key),name=entries.get(state.rip),
        read=(address,bytes)=>{try{return Buffer.from(this.memory.read(address,bytes)).toString('hex');}catch(_){return null;}},
        snapshot=()=>({tlsBitmapDescriptor:read(0x7300d000n,16),tlsBits:read(0x73000080n,8),
            expansionBitmap:read(0x7300d020n,16),lastError:read(state.gsBase+0x68n,4),
            bootCalls:this.bootstrapEvents?.calls.slice(-5),startupCalls:this.startup.calls.slice(-5)});
      if(returning){pending.delete(key);calls.push({processId:String(this.processId),callID:returning.id,function:returning.name,
          phase:'return',result:state.registers[0].toString(16),...snapshot()});}
      if(name){const id=++next,entry={processId:String(this.processId),callID:id,function:name,phase:'enter',
          args:[1,2,8,9].map(r=>state.registers[r].toString(16)),...snapshot()};
        if(name==='win32u.dll!NtGdiOpenDCW')try{
          const descriptor=new DataView(this.memory.read(state.registers[1],16).buffer),length=descriptor.getUint16(0,true);
          if(length<=1024&&length%2===0)entry.deviceName=new TextDecoder('utf-16le').decode(this.memory.read(descriptor.getBigUint64(8,true),length));
          const returnIP=new DataView(this.memory.read(state.registers[4],8).buffer).getBigUint64(0,true),owner=[...this.modules.values()].find(v=>returnIP>=v.image.base&&returnIP<v.image.base+BigInt(v.image.mappedSize));
          entry.returnSite=owner?{module:owner.name,rva:(returnIP-owner.image.base).toString(16)}:{address:returnIP.toString(16)};
        }catch(_){}
        calls.push(entry);
        try{const returnIP=new DataView(this.memory.read(state.registers[4],8).buffer).getBigUint64(0,true);
          pending.set(returnIP.toString(16)+':'+(state.registers[4]+8n).toString(16),{id,name});}catch(_){}
      }
    };
  }});
 }
};
process.on('exit',()=>fs.writeFileSync(output,JSON.stringify({scope:'Read-only original Wine startup call observations',calls,sourceSHA256,
    sourceChangedDuringExecution:sourceSHA256!==crypto.createHash('sha256').update(fs.readFileSync(__filename)).digest('hex'),
    guestStateModified:false,apiResultsReplaced:false,gameFilesModified:false,gameplayQualified:false},null,2)+'\n'));
require('./probe_webkit_game_portable.js');
