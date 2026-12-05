// SPDX-License-Identifier: GPL-2.0-or-later
// Owned, bounded AMD64 USER callbacks through Wine's original dispatcher.
// Guest instructions stay in the existing Wasm executor. No native entrypoint
// is synthesized, and callback returns never escape into another NT thread.
(function(root,factory) {
    const node=typeof module==='object'&&module.exports;
    const api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,
        node?require('./WindowsRuntime.js'):root.PCWindowsWasm);
    if(node)module.exports=api;else root.PCWindowsCallbacks=api;
})(globalThis,function(E,W) {
    'use strict';
    const MAX_U64=1n<<64n,RETURN=5,NO_CALLBACK=0xc0000258,BUFFER_SMALL=0xc0000023,
        STACK_OVERFLOW=0xc00000fd,privateState=new WeakMap(),
        blocked=new Set([4,0x5b,0xff,0x34,0x46,0x52,0xf5,0x85,0x53,0x2c,0x43]);
    class BoundaryFailure extends Error {
        constructor(status){super('USER callback boundary '+status.toString(16));this.status=status;}
    }
    const fail=status=>{throw new BoundaryFailure(status);};
    function cell(memory,address,bytes,permission=E.READ) {
        try {
            if(typeof address!=='bigint'||address<=0n||address+BigInt(bytes)>MAX_U64)fail(W.NT.ACCESS_VIOLATION);
            return memory.read(address,bytes,permission);
        }catch(error){if(error instanceof BoundaryFailure)throw error;fail(W.NT.ACCESS_VIOLATION);}
    }
    const word=bytes=>new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength).getBigUint64(0,true);
    class UserCallbacks {
        constructor(process,{budget=1000000,timeoutMs=5000,maximumDepth=16}={}) {
            if(!process||!(process.memory instanceof E.GuestMemory)||!process.unixChannel||
                process.busy||process.state!=='prepared'||process.userCallbacks||
                !Number.isInteger(budget)||budget<1||budget>10000000||
                !Number.isInteger(timeoutMs)||timeoutMs<1||timeoutMs>60000||
                !Number.isInteger(maximumDepth)||maximumDepth<1||maximumDepth>16)
                throw Error('Idle prepared Wine process required for USER callbacks');
            const entry=process.resolve('ntdll.dll','KiUserCallbackDispatcher');
            process.memory.read(entry,1,E.EXEC);
            const original=process.service.bind(process),own={process,entry,budget,timeoutMs,maximumDepth,
                channel:new E.HostCallChannel(process.memory),frames:[],retired:0,completed:0,returns:0,
                rejectedReturns:0,maximumObservedDepth:0,blockedCalls:0,closed:false,original};
            this.memory=process.memory;privateState.set(this,own);
            own.wrapper=gate=>this.handles()?this.call(gate):original(gate);
            process.userCallbacks=this;process.service=own.wrapper;
        }
        handles() {
            const own=privateState.get(this),number=Number(this.memory.state().registers[0]&0xffffffffn);
            return !own.closed&&(number===RETURN||(own.frames.length&&blocked.has(number)));
        }
        call(gate) {
            const own=privateState.get(this),boundary=own.channel.begin(gate),state=boundary.state,
                number=Number(state.registers[0]&0xffffffffn),frame=own.frames.at(-1);
            if(own.closed||!this.handles())throw Error('Undeclared callback service');
            if(number!==RETURN){own.blockedCalls++;return own.channel.finish(boundary,0xc0000002n);}
            const {args:a}=W.ntArguments(this.memory,3,gate);let status=0;
            if(!frame||frame.done)status=NO_CALLBACK;
            else if(state.gsBase!==frame.teb||own.process.scheduler?.current!==frame.thread)
                throw Error('USER callback return from a different thread');
            else {
                const length=Number(a[1]&0xffffffffn);
                if(length>frame.capacity)status=BUFFER_SMALL;
                else {
                    try {
                        const bytes=length?cell(this.memory,a[0],length):new Uint8Array();
                        frame.bytes=Uint8Array.from(bytes);frame.status=Number(a[2]&0xffffffffn);frame.done=true;
                    }catch(error){if(!(error instanceof BoundaryFailure))throw error;status=error.status;}
                }
            }
            if(status){own.rejectedReturns++;return own.channel.finish(boundary,BigInt(status));}
            own.returns++;
            // Stop before the syscall epilogue: invoke() restores the exact
            // parent boundary, whose window operation supplies its own result.
            return {schedulerAction:'callback-return'};
        }
        async invoke(id,payload,capacity,{wineGate=0x71000100n}={}) {
            const own=privateState.get(this),p=own.process,m=this.memory;
            if(own.closed)throw Error('USER callback service is closed');
            if(!Number.isInteger(id)||id<0||id>=1024||!(payload instanceof Uint8Array)||payload.length>65536||
                !Number.isInteger(capacity)||capacity<0||capacity>65536)throw Error('Bounded callback payload required');
            if(own.frames.length>=own.maximumDepth)return {status:STACK_OVERFLOW,bytes:new Uint8Array()};
            const boundary=own.channel.begin(wineGate),state=boundary.state,teb=state.gsBase,sp=state.registers[4],
                thread=p.scheduler?.current;
            if(!p.busy||!p.scheduler?.running||!thread||thread.teb!==teb||thread.state!=='ready'||
                (own.frames.length&&own.frames.at(-1).thread!==thread))throw Error('Owned runnable USER callback thread required');
            let base,exception;
            try {
                if(!teb||word(cell(m,teb+0x30n,8))!==teb)fail(W.NT.ACCESS_VIOLATION);
                const peb=word(cell(m,teb+0x60n,8));if(!peb)fail(W.NT.ACCESS_VIOLATION);
                const table=word(cell(m,peb+0x58n,8));if(!table)fail(W.NT.ACCESS_VIOLATION);
                const callback=word(cell(m,table+BigInt(id)*8n,8));cell(m,callback,1,E.EXEC);
                exception=cell(m,teb,8,E.READ|E.WRITE);
                const top=word(cell(m,teb+8n,8)),bottom=word(cell(m,teb+16n,8));
                if(bottom!==thread.stack||top!==thread.stack+BigInt(thread.stackBytes)||sp<bottom||sp>top)
                    fail(W.NT.ACCESS_VIOLATION);
                if(sp<0x58n+BigInt(payload.length))fail(STACK_OVERFLOW);
                base=(sp-0x58n-BigInt(payload.length))&~15n;
                if(base<bottom+40n)fail(STACK_OVERFLOW);
                cell(m,base-40n,Number(sp-base+40n),E.READ|E.WRITE);
            }catch(error){if(!(error instanceof BoundaryFailure))throw error;return {status:error.status,bytes:new Uint8Array()};}
            const copiedPayload=Uint8Array.from(payload),saved=m.saveContext(),parent=own.frames.at(-1),root=parent?parent.root:
                {deadline:performance.now()+own.timeoutMs,retired:0,pendingParent: wineGate===null?state.retired+1:0},
                frame={teb,thread,capacity,root,done:false,status:0,bytes:null},header=new Uint8Array(0x58),v=new DataView(header.buffer);
            v.setBigUint64(0x20,base+0x58n,true);v.setUint32(0x28,payload.length,true);v.setUint32(0x2c,id,true);
            v.setBigUint64(0x30,boundary.returnAddress??state.rip+2n,true);v.setBigUint64(0x38,0x33n,true);
            v.setBigUint64(0x40,BigInt(state.flags),true);v.setBigUint64(0x48,sp+(wineGate===null?0n:8n),true);v.setBigUint64(0x50,0x2bn,true);
            own.frames.push(frame);own.maximumObservedDepth=Math.max(own.maximumObservedDepth,own.frames.length);
            let slices=0,failed;
            try {
                m.writeLoader(base,header);if(copiedPayload.length)m.writeLoader(base+0x58n,copiedPayload);
                const registers=state.registers.slice();registers[4]=base;m.setState({...state,rip:own.entry,registers,status:E.STATUS.DISPATCH});
                const account=n=>{root.retired+=n;own.retired+=n;p.scheduler.retired+=n;};let prepaid=0;
                const runner=new W.RegionRunner(m,{returnAddress:0x71000fe0n,wineGate:0x71000100n,service:g=>{
                    // Raw SYSCALL stops in the same quantum as its preceding
                    // instructions. Charge those before a nested callback,
                    // otherwise nesting could reuse an already spent budget.
                    if(g===null){const n=m.state().retired;prepaid+=n;account(n);}return p.service(g);
                }});
                runner.cache=p.procedureCache;
                while(!frame.done) {
                    if(performance.now()>=root.deadline||root.retired>=own.budget||p.scheduler.retired+root.pendingParent>=p.scheduler.budget)
                        throw Error('USER callback instruction/time limit exceeded');
                    prepaid=0;const result=await runner.step(Math.min(2000,own.budget-root.retired,p.scheduler.budget-p.scheduler.retired-root.pendingParent));
                    account(result.retired-prepaid);
                    if(result.reason!=='dispatch'&&result.reason!=='callback-return')throw Error('USER callback changed scheduling state');
                    if(p.scheduler.current!==thread||thread.state!=='ready'||m.state().gsBase!==teb)
                        throw Error('USER callback changed thread ownership');
                    if(++slices%32===0)await new Promise(resolve=>setTimeout(resolve,0));
                }
                own.completed++;return {status:frame.status,bytes:frame.bytes};
            }catch(error) {
                error.callbackState={id,depth:own.frames.length,rip:m.state().rip.toString(16),retired:root.retired};failed=error;throw error;
            }finally {
                own.frames.pop();
                try{m.restoreContext(saved);cell(m,teb,8,E.WRITE);m.writeLoader(teb,exception);}
                catch(error){if(failed)error.callbackFailure=String(failed);throw error;}
            }
        }
        stats() {
            const own=privateState.get(this);
            return Object.freeze({completed:own.completed,returns:own.returns,rejectedReturns:own.rejectedReturns,
                maximumDepth:own.maximumObservedDepth,activeDepth:own.frames.length,blockedCalls:own.blockedCalls,
                retired:own.retired,closed:own.closed,originalWineDispatcher:true,nativeExecutableAllocation:false});
        }
        close() {
            const own=privateState.get(this);this.memory.assertMutable();if(own.frames.length)throw Error('Active USER callback cannot close');
            if(!own.closed){if(own.process.service!==own.wrapper)throw Error('USER callback service ownership changed');
                own.process.service=own.original;own.process.userCallbacks=null;own.closed=true;}
        }
    }
    return Object.freeze({UserCallbacks});
});
