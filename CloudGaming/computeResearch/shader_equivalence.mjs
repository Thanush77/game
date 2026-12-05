// Conservative structural specialization of the existing straight-line DXBC
// model. Equal expression graphs may share an answer; no approximate algebra,
// floating-point reassociation, game execution or network operation is added.
const fail = message=>{throw Error(message);};
const OPS = new Set(['mov','iadd','ishr','ishl','udiv','utof','mul','add','dp4']);

export function vertexEquivalence(program, finiteDomain = 36) {
  if (!program?.executable || !Object.isFrozen(program)) fail('UnsupportedProgram');
  if (Object.keys(program.declarations.outputs).some(slot=>!['0','1'].includes(slot))) fail('UnsupportedOutputRegister');
  const instructions=[];
  for(const ins of program.instructions){
    if(ins.name.startsWith('dcl_')||ins.name==='customdata')continue;
    if(ins.name==='ret')break;
    if(!OPS.has(ins.name)||ins.extensions.length)fail('UnsupportedSymbolicOperation');
    instructions.push(ins);
  }
  const inputReads=[];
  const visit=a=>{if(a.type===1)inputReads.push(a);for(const index of a.indices)if(index.relative)visit(index.relative);};
  for(const ins of instructions)for(const a of ins.operands)visit(a);
  if(!inputReads.length) return Object.freeze({kind:'no-vertex-dependency',representatives:[],normalize:v=>v});
  const divider=instructions.find(ins=>ins.name==='udiv'&&ins.operands[2]===inputReads[0]);
  const simpleInput=inputReads.length===1&&inputReads[0].modifier===0&&
    inputReads[0].indices.length===1&&!inputReads[0].indices[0].relative&&
    inputReads[0].indices[0].immediate===0&&inputReads[0].swizzle.every(c=>c===0);
  const divisor=divider?.operands[3];
  const period=simpleInput&&divider&&divider.operands[0].type===13&&!divider.saturate&&
    divisor.type===4&&divisor.components===1&&!divisor.modifier&&divisor.immediate[0]>0&&
    divisor.immediate[0]<=256 ? divisor.immediate[0] : null;
  // This all-u32 quotient is admitted ONLY when the sole external vertex read
  // is the dividend of a constant unsigned remainder and its quotient is null.
  // All later computation then depends on that vertex only through v % period.
  const domain=period??finiteDomain;
  if(!Number.isInteger(domain)||domain<1||domain>256)fail('FiniteDomain');
  const interned=new Map();
  function intern(form,constant=null){const key=JSON.stringify(form);if(!interned.has(key))interned.set(key,interned.size);return {id:interned.get(key),constant};}
  const literal=n=>intern(['bits',n>>>0],n>>>0);
  const expression=(op,args)=>intern([op,...args.map(a=>a.id)]);
  function evaluate(vertex){
    const temps=Array(program.declarations.temps*4),outputs=Array(128),indexed={};
    for(const [slot,d]of Object.entries(program.declarations.indexable))indexed[slot]=Array(d.size*4);
    function index(a){const relative=a.relative?read(a.relative,0).constant:0;if(relative===null)fail('SymbolicAddress');const n=a.immediate+relative;if(!Number.isInteger(n)||n<0||n>4096)fail('IndexBounds');return n;}
    function location(a){
      const indices=a.indices.map(index);let values,offset=0;
      if(a.type===0){values=temps;offset=indices[0]*4;}
      else if(a.type===2){if(!program.declarations.outputs[indices[0]])fail('OutputDeclaration');values=outputs;offset=indices[0]*4;}
      else if(a.type===3){values=indexed[indices[0]];offset=indices[1]*4;}
      else fail('SymbolicLocation');
      if(!values||offset<0||offset+4>values.length)fail('LocationBounds');return {values,offset};
    }
    function read(a,lane){
      const component=a.swizzle[lane];let node;
      if(a.type===4)node=literal(a.immediate[a.components===1?0:component]);
      else if(a.type===1){
        const slot=index(a.indices[0]);if(!program.declarations.inputs[slot]||!(program.declarations.inputs[slot].mask>>component&1))fail('InputBounds');
        node=slot===0&&component===0?literal(vertex):intern(['input',slot,component]);
      }else if(a.type===8){
        const [slot,vector]=a.indices.map(index);if(!program.declarations.constants[slot]||vector>=program.declarations.constants[slot])fail('ConstantBounds');
        node=intern(['constant-buffer',slot,vector*4+component]);
      }else if(a.type===9){
        const at=index(a.indices[0])*4+component;if(at>=program.immediateConstants.length)fail('ImmediateBounds');node=literal(program.immediateConstants[at]);
      }else{const ref=location(a);node=ref.values[ref.offset+component];if(!node)fail('UninitializedSymbolicRead');}
      if(a.modifier){
        if(node.constant===null)node=intern(['raw-modifier',a.modifier,node.id]);
        else{let n=node.constant;if(a.modifier===1)n^=0x80000000;else if(a.modifier===2)n&=0x7fffffff;else if(a.modifier===3)n=(n&0x7fffffff)|0x80000000;else fail('Modifier');node=literal(n);}
      }
      return node;
    }
    function write(dest,values,saturate){
      if(dest.type===13)return;
      if(![0,2,3].includes(dest.type)||dest.modifier||dest.selection!==0)fail('Destination');
      const ref=location(dest);
      for(let lane=0;lane<4;lane++)if(dest.mask>>lane&1)ref.values[ref.offset+lane]=saturate?expression('saturate',[values[lane]]):values[lane];
    }
    for(const ins of instructions){
      const args=ins.operands;
      if(ins.name==='udiv'){
        const values=[[],[]];
        for(let lane=0;lane<4;lane++)if((args[0].mask|args[1].mask)>>lane&1){
          const a=read(args[2],lane),b=read(args[3],lane);
          if(a.constant===null||b.constant===null){values[0][lane]=expression('u32-div',[a,b]);values[1][lane]=expression('u32-rem',[a,b]);}
          else{values[0][lane]=literal(b.constant?Math.floor(a.constant/b.constant):0xffffffff);values[1][lane]=literal(b.constant?a.constant%b.constant:0xffffffff);}
        }
        write(args[0],values[0],false);write(args[1],values[1],false);continue;
      }
      const values=[];let dot;
      if(ins.name==='dp4')dot=expression('unfused-f32-ftz-dp4', [0,1,2,3].flatMap(l=>[read(args[1],l),read(args[2],l)]));
      for(let lane=0;lane<4;lane++)if(args[0].mask>>lane&1){
        if(ins.name==='dp4'){values[lane]=dot;continue;}
        const a=read(args[1],lane),b=args[2]?read(args[2],lane):null;
        if(ins.name==='mov')values[lane]=a;
        else if(['iadd','ishr','ishl'].includes(ins.name)&&a.constant!==null&&b.constant!==null){
          values[lane]=literal(ins.name==='iadd'?a.constant+b.constant:ins.name==='ishr'?(a.constant|0)>>(b.constant&31):a.constant<<(b.constant&31));
        }else values[lane]=expression(ins.name,[a,...(b?[b]:[])]);
      }
      write(args[0],values,ins.saturate);
    }
    const result=[];
    for(const slot of [0,1])for(let lane=0;lane<4;lane++){
      if(program.declarations.outputs[slot]?.mask>>lane&1){const node=outputs[slot*4+lane];if(!node)fail('UninitializedSymbolicOutput');result.push(node.id);}
      else result.push(literal(0).id);
    }
    return JSON.stringify(result);
  }
  const representatives=[],mapping=[],seen=new Map();
  for(let vertex=0;vertex<domain;vertex++){
    const graph=evaluate(vertex);if(!seen.has(graph)){seen.set(graph,vertex);representatives.push(vertex);}mapping.push(seen.get(graph));
  }
  function normalize(vertex){
    if(!Number.isInteger(vertex)||vertex<0||vertex>0xffffffff)fail('VertexDomain');
    if(period!==null)return mapping[vertex%period];
    if(vertex>=domain)fail('VertexDomain');return mapping[vertex];
  }
  return Object.freeze({kind:period===null?'finite-domain-expression-identity':'sole-input-unsigned-remainder',
    domain:period===null?domain:'all-u32',period,representatives:Object.freeze(representatives),
    mapping:Object.freeze(mapping),expressionNodes:interned.size,normalize});
}

export function projectedPlan(plan,equivalence){
  return Object.freeze({key(bindings){
    plan.validate(bindings);
    if(equivalence.kind==='no-vertex-dependency')return plan.key(bindings);
    const vertex=bindings.inputs[0].slice();vertex[0]=equivalence.normalize(vertex[0]);
    return plan.key({inputs:{...bindings.inputs,0:vertex},constants:bindings.constants});
  }});
}
