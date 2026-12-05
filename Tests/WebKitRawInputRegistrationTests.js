// Original USER32/Win32u raw-input metadata APIs. Registrations do not imply
// physical devices, focus, input delivery or fabricated WM_INPUT messages.
'use strict';
const fs=require('fs'),E=require('../PCGameRuntime/WebKitGuestEngine/X64Wasm.js'),
 W=require('../PCGameRuntime/WebKitGuestEngine/WindowsRuntime.js'),U=require('../PCGameRuntime/WebKitGuestEngine/WindowsWindows.js');
(async()=>{
 let checks=0,originalCalls=0;const check=(ok,message)=>{checks++;if(!ok)throw Error(message);},
  read=name=>new Uint8Array(fs.readFileSync('ThirdParty/build/wine-interpreter-x64/dlls/'+name.replace('.dll','')+'/x86_64-windows/'+name)),
  driver=new W.PortableImage(read('win32u.dll')),client=new W.PortableImage(read('user32.dll')).relocated(0x178000000n),
  names=[['NtUserRegisterRawInputDevices','RegisterRawInputDevices',0x14fa,'registerRawInput'],
   ['NtUserGetRegisteredRawInputDevices','GetRegisteredRawInputDevices',0x1442,'registeredRawInput'],
   ['NtUserGetRawInputDeviceList','GetRawInputDeviceList',0x1440,'rawInputDeviceList'],
   ['NtUserGetRawInputDeviceInfo','GetRawInputDeviceInfoW',0x143f,'rawInputDeviceInfo'],
   ['NtUserGetRawInputData','GetRawInputData',0x143e,'rawInputData'],
   ['NtUserGetRawInputBuffer','GetRawInputBuffer',0x143d,'rawInputBuffer']],
  CODE=0x71000000n,STACK=0x72000000n,DATA=0x73000000n,TEB=0x74000000n,INPUT=DATA,COUNT=DATA+0x1800n,OUTPUT=DATA+0x2020n,
  same=(a,b)=>a.length===b.length&&a.every((value,i)=>value===b[i]),UINT_FAIL=0xffffffffn,
  encode=records=>{const bytes=new Uint8Array(records.length*16),v=new DataView(bytes.buffer);records.forEach(([page,usage,flags,target],i)=>{
   v.setUint16(i*16,page,true);v.setUint16(i*16+2,usage,true);v.setUint32(i*16+4,flags,true);v.setBigUint64(i*16+8,target,true);});return bytes;},
  decode=bytes=>{const v=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);return Array.from({length:bytes.length/16},(_,i)=>
   [v.getUint16(i*16,true),v.getUint16(i*16+2,true),v.getUint32(i*16+4,true),v.getBigUint64(i*16+8,true)]);},
  recordsEqual=(a,b)=>a.length===b.length&&a.every((row,i)=>same(row,b[i]));
 const source=fs.readFileSync('ThirdParty/build/wine-interpreter-x64-src/dlls/win32u/rawinput.c','utf8');
 check(source.includes('if ((devices[i].dwFlags & RIDEV_INPUTSINK) && !devices[i].hwndTarget)')&&
  source.includes('if ((devices[i].dwFlags & RIDEV_REMOVE) && devices[i].hwndTarget)'),
  'Registration validation is pinned to original Wine INPUTSINK/REMOVE rules');
 for(const gate of [false,true]){
  const m=new E.GuestMemory(1024);driver.map(m);client.map(m);
  for(const binding of client.imports())if(names.some(([name])=>name===binding.symbol))
   m.writeLoader(client.base+BigInt(binding.iat),W.wordBytes(driver.export(binding.symbol)));
  m.map(CODE,4096,E.READ|E.EXEC,new Uint8Array(4096).fill(0xc3));m.map(STACK,8192,E.READ|E.WRITE);
  m.map(DATA,0x5000,E.READ|E.WRITE);m.map(TEB,8192,E.READ|E.WRITE);
  const shared=new Uint8Array(8192);shared[0x308]=Number(gate);shared.set(W.wordBytes(CODE+256n),4096);m.map(0x7ffe0000n,8192,E.READ,shared);
  const original=()=>{throw Error('No remaining raw-input service');},p={memory:m,user:{},busy:false,state:'prepared',
   service:original,userCallbacks:{stats:()=>({activeDepth:0})}},service=new U.WindowServices(p),
   runner=new W.RegionRunner(m,{returnAddress:CODE+0xff0n,wineGate:gate?CODE+256n:null,service:g=>p.service(g),budget:10000,timeoutMs:5000}),
   put=(at,value)=>m.writeLoader(at,W.wordBytes(BigInt(value)).slice(0,4)),u32=at=>new DataView(m.read(at,4).buffer).getUint32(0,true),
   putError=()=>put(TEB+0x68n,0x33445566),error=()=>u32(TEB+0x68n),
   invoke=async(address,args)=>{
    const regs=Array.from({length:16},(_,i)=>0x123456789abc0000n+BigInt(i)),rsp=STACK+7000n;
    regs[4]=rsp;for(const [i,r] of [1,2,8,9].entries())regs[r]=args[i]??0n;
    m.writeLoader(rsp,W.wordBytes(CODE+0xff0n));for(let i=4;i<args.length;i++)m.writeLoader(rsp+40n+BigInt(i-4)*8n,W.wordBytes(args[i]));
    m.setState({rip:address,registers:regs,gsBase:TEB});const result=await runner.run(),state=m.state();originalCalls++;
    check(result.returned&&result.hostCalls===1&&state.registers[4]===rsp+8n&&
     [3,5,6,7,12,13,14,15].every(i=>state.registers[i]===regs[i]),'Original raw-input wrapper preserves Win64 nonvolatile state');return result.value;
   },call=(name,args,publicAPI=false)=>invoke((publicAPI?client:driver).export(name),args),
   register=(records,publicAPI=false,size=16n,pointer=INPUT)=>{
    if(records.length)m.writeLoader(pointer,encode(records));return call(publicAPI?'RegisterRawInputDevices':'NtUserRegisterRawInputDevices',
     [pointer,BigInt(records.length),size],publicAPI);
   },query=(pointer=OUTPUT,capacity=256,publicAPI=false,size=16n,count=COUNT)=>{
    if(count)put(count,capacity);return call(publicAPI?'GetRegisteredRawInputDevices':'NtUserGetRegisteredRawInputDevices',[pointer,count,size],publicAPI);
   },current=async()=>{check(await query()===BigInt(u32(COUNT)),'Registered query returns its actual process-owned count');return decode(m.read(OUTPUT,u32(COUNT)*16));},
   failure=async(action,expectedError,message,expectedRecords)=>{
    putError();check(await action()===0n&&error()===expectedError,message);
    check(recordsEqual(await current(),expectedRecords),'Rejected registration preserves every previous record');
   };
  for(const [name,,id,key] of names){const stub=m.read(driver.export(name),8);
   check(stub[3]===0xb8&&new DataView(stub.buffer).getUint32(4,true)===id&&U.IDS[key]===id,
    'Exact pinned original raw-input syscall selector '+name);}
  putError();check(await register([],false,16n,0n)===1n&&error()===0x33445566,'Empty registration accepts NULL data without reading any record');
  putError();check(await query(0n,0,true)===0n&&u32(COUNT)===0&&error()===0x33445566,'Original public count negotiation reports no initial registrations');
  const a=[1,6,0,0n],b=[1,2,0x30,0n],foreign=0xfedcba9876543210n;
  putError();check(await register([a,b],true)===1n&&error()===0x33445566,'Original public registration accepts a complete keyboard/mouse metadata batch');
  let expected=[b,a];check(recordsEqual(await current(),expected),'Registered metadata is sorted by usage page and usage');
  const replacement=[1,2,0x80002100,foreign];putError();check(await register([replacement])===1n&&error()===0x33445566,
   'Replacement stores unknown flag bits and the complete target handle without claiming device delivery');
  expected=[replacement,a];check(recordsEqual(await current(),expected),'A usage key replaces exactly one previous process registration');
  const duplicate=[1,6,0x2000,foreign];check(await register([[1,6,0,1n],duplicate])===1n,'Duplicate keys in one batch retain the final record');
  expected=[replacement,duplicate];check(recordsEqual(await current(),expected),'Duplicate replacement never increases the number of unique usage keys');
  check(await register([],false,16n,0n)===1n&&recordsEqual(await current(),expected),'A zero-count call preserves existing process registrations');
  await failure(()=>register([[2,3,0,0n]],false,15n),87,'Wrong RAWINPUTDEVICE stride fails with FALSE/87',expected);
  await failure(()=>register([[2,3,0,0n],[2,4,0x100,0n]]),87,'A late INPUTSINK validation failure rejects the whole batch',expected);
  await failure(()=>register([[2,3,0,0n],[1,6,1,foreign]]),87,'REMOVE with a non-NULL target rejects the whole batch',expected);
  const short=0x75000000n,partial=encode([[2,3,0,0n]]).slice(0,15);m.map(short,15,E.READ,partial);
  await failure(()=>call('NtUserRegisterRawInputDevices',[short,1n,16n]),998,'A short record is rejected before registration mutation',expected);
  await failure(()=>call('NtUserRegisterRawInputDevices',[0n,1n,16n]),998,'Nonzero count with NULL data is not a successful registration',expected);
  await failure(()=>call('NtUserRegisterRawInputDevices',[0xdeadbeefn,257n,16n]),8,'The bounded call count fails before reading oversized input',expected);
  m.writeLoader(INPUT,encode([[2,3,0,0n]]));m.protectRange(INPUT,16,E.READ);
  check(await call('NtUserRegisterRawInputDevices',[INPUT,1n,16n])===1n,'Read-only registration input is copied without a write requirement');m.protectRange(INPUT,16,E.READ|E.WRITE);
  expected.push([2,3,0,0n]);check(recordsEqual(await current(),expected),'Independent usage pages retain sorted metadata');
  m.writeLoader(OUTPUT-16n,new Uint8Array(96).fill(0xa5));putError();
  check(await query(OUTPUT,1,true)===UINT_FAIL&&u32(COUNT)===3&&error()===122&&m.read(OUTPUT-16n,96).every(x=>x===0xa5),
   'Insufficient capacity updates only the required count and preserves every output byte');
  putError();check(await query(0xdeadbeefn,1)===UINT_FAIL&&u32(COUNT)===3&&error()===122,
   'An insufficient-capacity query does not dereference the array pointer');
  for(const [pointer,capacity,size,count] of [[OUTPUT,0,16n,COUNT],[OUTPUT,4,15n,COUNT],[0n,4,16n,0n]]){
   putError();check(await query(pointer,capacity,false,size,count)===UINT_FAIL&&error()===87&&(!count||u32(count)===capacity),
    'Invalid registered-query metadata returns UINT_MAX/87 without changing the count');
  }
  put(COUNT,4);m.protectRange(COUNT,4,E.READ);putError();
  check(await call('NtUserGetRegisteredRawInputDevices',[OUTPUT,COUNT,16n])===UINT_FAIL&&error()===998&&u32(COUNT)===4,
   'A read-only required-count cell fails before publishing array records');m.protectRange(COUNT,4,E.READ|E.WRITE);
  m.writeLoader(OUTPUT-16n,new Uint8Array(96).fill(0xa5));m.protectRange(OUTPUT+24n,4,E.READ);putError();
  check(await query(OUTPUT,4)===UINT_FAIL&&error()===998&&u32(COUNT)===4&&m.read(OUTPUT-16n,96).every(x=>x===0xa5),
   'A denied interior output field prevents partial records and count publication');m.protectRange(OUTPUT+24n,4,E.READ|E.WRITE);
  m.writeLoader(OUTPUT-16n,new Uint8Array(96).fill(0xa5));put(OUTPUT+4n,4);const overlap=m.read(OUTPUT-16n,96);putError();
  check(await call('NtUserGetRegisteredRawInputDevices',[OUTPUT,OUTPUT+4n,16n])===UINT_FAIL&&error()===87&&same(m.read(OUTPUT-16n,96),overlap),
   'Overlapping array/count destinations are rejected atomically by the bounded provider');
  putError();check(await query(OUTPUT,4,true)===3n&&u32(COUNT)===3&&error()===0x33445566&&
   recordsEqual(decode(m.read(OUTPUT,48)),expected),'Original public query publishes the exact x64 record layout and required count');
  check(await register([[99,99,1,0n],[1,2,1,0n]])===1n,'Removing an unknown key is harmless and a known key is removed');
  expected=expected.slice(1);check(recordsEqual(await current(),expected),'Removal preserves every unrelated registration');
  // Empty physical inventory stays distinct from registered process usages.
  putError();put(COUNT,99);check(await call('NtUserGetRawInputDeviceList',[0n,COUNT,16n])===0n&&u32(COUNT)===0&&error()===0x33445566,
   'Empty physical device enumeration negotiates an actual zero count');
  m.writeLoader(OUTPUT,new Uint8Array(48).fill(0xa5));put(COUNT,7);m.protectRange(COUNT,4,E.READ);putError();
  check(await call('GetRawInputDeviceList',[OUTPUT,COUNT,16n],true)===0n&&u32(COUNT)===7&&error()===0x33445566&&
   m.read(OUTPUT,48).every(x=>x===0xa5),'Empty non-NULL device enumeration preserves even a read-only capacity count and output');m.protectRange(COUNT,4,E.READ|E.WRITE);
  putError();check(await call('NtUserGetRawInputDeviceList',[0n,0n,15n])===UINT_FAIL&&error()===87,'Device-list size validation precedes NULL-count validation');
  putError();check(await call('NtUserGetRawInputDeviceList',[0n,0n,16n])===UINT_FAIL&&error()===998,'A valid-size device-list query requires a count destination');
  for(const command of [0x20000005n,0x2000000bn,0x20000007n]){
   put(COUNT,123);putError();check(await call('GetRawInputDeviceInfoW',[foreign,command,0xdeadbeefn,COUNT],true)===UINT_FAIL&&error()===6&&u32(COUNT)===123,
    'No physical device handle or output is fabricated for a supported information command');
  }
  putError();check(await call('NtUserGetRawInputDeviceInfo',[foreign,0n,0n,0n])===UINT_FAIL&&error()===998,'Device-info NULL size takes precedence over an invalid command');
  putError();check(await call('NtUserGetRawInputDeviceInfo',[foreign,0n,0n,COUNT])===UINT_FAIL&&error()===87,'Unknown device-info command reports INVALID_PARAMETER');
  putError();check(await call('GetRawInputData',[foreign,0n,0n,0n,0n],true)===UINT_FAIL&&error()===6,
   'Without any queued raw input, the original data query reports INVALID_HANDLE before other arguments');
  // With no queued raw events, buffer reads return no records and next-size0.
  // The size destination is still a real output; the buffer is never touched.
  m.writeLoader(OUTPUT,new Uint8Array(48).fill(0xa5));put(COUNT,123);putError();
  check(await call('GetRawInputBuffer',[OUTPUT,COUNT,24n],true)===0n&&u32(COUNT)===0&&error()===0x33445566&&
   m.read(OUTPUT,48).every(x=>x===0xa5),'Original public empty raw-buffer query writes only next-size zero and preserves LastError');
  put(COUNT,123);putError();check(await call('NtUserGetRawInputBuffer',[0xdeadbeefn,COUNT,24n])===0n&&u32(COUNT)===0&&error()===0x33445566,
   'An empty queue never dereferences a non-NULL raw-data buffer');
  put(COUNT,123);m.protectRange(COUNT,4,E.WRITE);putError();
  check(await call('NtUserGetRawInputBuffer',[0n,COUNT,24n])===0n&&error()===0x33445566,
   'NULL-data size negotiation writes its size destination without requiring a readable input count');
  m.protectRange(COUNT,4,E.READ|E.WRITE);check(u32(COUNT)===0,'Write-only size negotiation publishes exactly zero next-size');
  putError();check(await call('NtUserGetRawInputBuffer',[0n,0n,23n])===UINT_FAIL&&error()===87,
   'Raw-buffer header-size validation precedes NULL-size validation');
  putError();check(await call('GetRawInputBuffer',[0n,0n,24n],true)===UINT_FAIL&&error()===87,
   'A valid raw-buffer header still requires the size destination');
  put(COUNT,123);m.protectRange(COUNT,4,E.READ);putError();
  check(await call('NtUserGetRawInputBuffer',[OUTPUT,COUNT,24n])===UINT_FAIL&&error()===998&&u32(COUNT)===123&&
   m.read(OUTPUT,48).every(x=>x===0xa5),'A read-only raw-buffer size fails without writing any data or count');
  m.protectRange(COUNT,4,E.READ|E.WRITE);putError();
  check(await call('NtUserGetRawInputBuffer',[0n,0xdeadbeefn,24n])===UINT_FAIL&&error()===998,
   'An unmapped raw-buffer size is an explicit NOACCESS failure');
  // Fill the real metadata bound, then atomically remove+add without widening
  // it. Registrations remain available to queries, independent of inventory.
  check(await register(expected.map(([page,usage])=>[page,usage,1,0n]))===1n,'Cleanup removes existing process registrations');
  const maximum=Array.from({length:256},(_,i)=>[4,i,0,0n]);check(await register(maximum,true)===1n,'The exact256-record metadata bound is usable');
  await failure(()=>register([[5,1,0,0n]]),8,'Exceeding the process metadata bound fails atomically',maximum);
  check(await register([[4,0,1,0n],[5,1,0,0n]])===1n,'Remove+add is accepted when the final unique-record count stays bounded');
  const finalRecords=[...maximum.slice(1),[5,1,0,0n]];check(recordsEqual(await current(),finalRecords),'Bounded replacement produces exactly256 process-owned records');
  const stats=service.stats().rawInput;check(stats.registered===256&&stats.maximumRegistrations===256&&stats.physicalDevices===0&&
   stats.eventDeliveryAvailable===false,'Ownership diagnostics distinguish registered metadata from absent physical devices and event delivery');
  service.close();check(!service.supports(U.IDS.registerRawInput)&&!service.supports(U.IDS.registeredRawInput)&&p.windows===null,
   'Closing the provider clears registration ownership and unregisters raw-input routes');
  check(service.stats().rawInput.registered===0,'Provider close releases every process registration');
  let rejected=false;try{await call('NtUserRegisterRawInputDevices',[0n,0n,16n]);}catch(error){rejected=String(error).includes('No remaining');}
  check(rejected,'A closed provider cannot fabricate successful input registration');
  for(const mapping of [...m.mappings])m.unmap(mapping.base);check(m.usage().mappedBytes===0,'Both original ABI routes release every fixture mapping');
 }
 console.log(JSON.stringify({passed:true,checks,originalCalls,originalNtRoutes:2,originalUSER32:true,recordBytes:16,maximumRegistrations:256,
  atomicRegistration:true,sortedQueries:true,physicalInputDevices:0,nativeInputDelivery:false,gameplayQualified:false}));
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
