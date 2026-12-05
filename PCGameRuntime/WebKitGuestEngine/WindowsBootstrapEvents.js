/* Event handles created during original DLL attach share the game scheduler's
 * real event table. This supports create/set/reset/close before scheduling;
 * it does not pretend to execute worker threads or satisfy blocking waits. */
(function(root,factory){const node=typeof module==='object'&&module.exports,
    api=factory(node?require('./X64Wasm.js'):root.PCX64Wasm,node?require('./WindowsRuntime.js'):root.PCWindowsWasm,
        node?require('./WindowsThreads.js'):root.PCWindowsThreads);
    if(node)module.exports=api;else root.PCWindowsBootstrapEvents=api;
})(globalThis,function(E,W,T){'use strict';
class BootstrapEvents {
    constructor(process,scheduler) {
        if(process.busy||process.state!=='prepared'||scheduler.process!==process||process.scheduler!==scheduler||scheduler.running)
            throw Error('Owned idle event bootstrap required');
        this.process=process;this.scheduler=scheduler;this.channel=new E.HostCallChannel(process.memory);this.calls=[];
    }
    supports(number) {return !this.scheduler.running&&([T.IDS.createEvent,T.IDS.setEvent,T.IDS.resetEvent,T.IDS.createSemaphore,T.IDS.releaseSemaphore,
        T.IDS.createMutant,T.IDS.releaseMutant,T.IDS.queryMutant,T.IDS.openDirectory].includes(number)||
        number===T.IDS.close&&this.scheduler.objects.has(this.scheduler.canonicalHandle(this.process.memory.state().registers[10])));}
    call(gate) {
        const number=Number(this.process.memory.state().registers[0]&0xffffffffn);
        if(!this.supports(number))throw Error('Unsupported bootstrap event operation');
        return this.channel.local(()=>{
            const {args}=W.ntArguments(this.process.memory,number===T.IDS.openDirectory?3:number===T.IDS.createMutant?4:number===T.IDS.queryMutant?5:
                [T.IDS.createEvent,T.IDS.createSemaphore].includes(number)?5:
                number===T.IDS.releaseSemaphore?3:number===T.IDS.close?1:2,gate);let result;
            try{result=this.scheduler.operate(number,args,gate);}catch(error){
                if(!Number.isInteger(error.status)||error.status<0||error.status>0xffffffff)throw error;result=error.status;
            }
            this.calls.push({number,status:result,kind:gate===null?'syscall':'wine-nt'});return result;
        },{wineGate:gate});
    }
}return {BootstrapEvents};});
