// Research component: conservative dependency keys for the validated, straight-
// line DXBC subset. No game execution, networking or executor allocation here.
const OPS = new Set(['mov','iadd','ishr','ishl','udiv','utof','mul','add','dp4']);
const fail = message => { throw Error(message); };
const ownedWords = (value, size, exact = false) => {
  if (!(value instanceof Uint32Array) || (exact ? value.length !== size : value.length < size) ||
      (typeof SharedArrayBuffer !== 'undefined' && value.buffer instanceof SharedArrayBuffer)) fail('BindingNotOwnedOrSized');
};

export function dependencyPlan(program) {
  if (!program?.executable || !Object.isFrozen(program)) fail('UnsupportedProgram');
  const fields = new Map(), inputSlots = new Set();
  function input(slot, lane) {
    const declaration = program.declarations.inputs[slot];
    if (!declaration || !(declaration.mask >> lane & 1)) fail('InputComponentNotDeclared');
    inputSlots.add(slot); fields.set(`i:${slot}:${lane}`, {file:'inputs',slot,index:lane});
  }
  function read(a, lanes) {
    if (!a || ![0,1,2,3,4,8,9].includes(a.type)) fail('UnsupportedRead');
    for (const index of a.indices) if (index.relative) read(index.relative,[0]);
    if (a.type === 1) {
      if (a.indices.length !== 1 || a.indices[0].relative) fail('DynamicInputIndex');
      for (const lane of lanes) input(a.indices[0].immediate,a.swizzle[lane]);
    } else if (a.type === 8) {
      if (a.indices.length !== 2 || a.indices.some(i=>i.relative)) fail('DynamicConstantIndex');
      const [slot,vector] = a.indices.map(i=>i.immediate);
      if (!program.declarations.constants[slot] || vector >= program.declarations.constants[slot]) fail('ConstantBounds');
      for (const lane of lanes) {
        const index = vector*4+a.swizzle[lane];
        fields.set(`c:${slot}:${index}`,{file:'constants',slot,index});
      }
    }
    // Temp/output/indexable contents originate in earlier tracked sources or
    // literal program data. Every executed source is included, even dead ones.
  }
  for (const instruction of program.instructions) {
    const {name,operands} = instruction;
    if (name.startsWith('dcl_') || name === 'customdata') continue;
    if (name === 'ret') break;
    if (!OPS.has(name) || instruction.extensions.length) fail('UnsupportedInstruction');
    const destinations = name === 'udiv' ? 2 : 1;
    let mask = 0;
    for (const dest of operands.slice(0,destinations)) {
      if (![0,2,3,13].includes(dest.type)) fail('UnsupportedDestination');
      mask |= dest.mask;
      for (const index of dest.indices) if (index.relative) read(index.relative,[0]);
    }
    const lanes = name === 'dp4' ? [0,1,2,3] : [0,1,2,3].filter(l=>mask>>l&1);
    for (const source of operands.slice(destinations)) read(source,lanes);
  }
  const required = Object.freeze([...fields.entries()].sort(([a],[b])=>a.localeCompare(b))
    .map(([,field])=>Object.freeze(field)));
  function validate(bindings) {
    if (!bindings || !bindings.inputs || !bindings.constants) fail('MissingBindings');
    for (const [slot,count] of Object.entries(program.declarations.constants)) ownedWords(bindings.constants[slot],count*4);
    for (const slot of inputSlots) ownedWords(bindings.inputs[slot],4,true);
  }
  function key(bindings, policy = 'dependencies') {
    validate(bindings);
    if (policy === 'dependencies') return 'D'+required.map(f=>bindings[f.file][f.slot][f.index].toString(16).padStart(8,'0')).join('');
    if (policy !== 'full') fail('KeyPolicy');
    return 'F'+JSON.stringify(['inputs','constants'].map(file=>
      Object.keys(bindings[file]).sort((a,b)=>Number(a)-Number(b)).map(slot=>{
        const words = bindings[file][slot]; ownedWords(words,0);
        if (words.length > 16384) fail('BindingTooLarge');
        return [file,slot,Array.from(words)];
      })));
  }
  return Object.freeze({fields:required,key,validate});
}

export class ShaderMemo {
  #plan; #policy; #capacity; #entries = new Map(); #pending = new WeakMap(); #epoch = 0;
  hits = 0; misses = 0;
  constructor(plan,capacity,policy = 'dependencies') {
    if (!Number.isInteger(capacity) || capacity < 0 || capacity > 4096) fail('Capacity');
    this.#plan = plan; this.#capacity = capacity; this.#policy = policy;
  }
  lookup(bindings) {
    const key = this.#plan.key(bindings,this.#policy), stored = this.#entries.get(key);
    if (stored) {
      this.hits++; this.#entries.delete(key); this.#entries.set(key,stored);
      return {kind:'hit',output:stored.slice()};
    }
    this.misses++;
    const ticket = Object.freeze({}); this.#pending.set(ticket,{key,epoch:this.#epoch});
    return {kind:'miss',ticket};
  }
  // Only a completed, verified original-executor result may be supplied here.
  // An unseen key stays a miss; this component never invents a replacement.
  admit(ticket,bindings,output) {
    const pending = this.#pending.get(ticket); this.#pending.delete(ticket);
    if (!pending || pending.epoch !== this.#epoch || !this.#capacity) return false;
    if (this.#plan.key(bindings,this.#policy) !== pending.key) return false;
    ownedWords(output,8,true);
    this.#entries.delete(pending.key); this.#entries.set(pending.key,output.slice());
    while (this.#entries.size > this.#capacity) this.#entries.delete(this.#entries.keys().next().value);
    return true;
  }
  reset() { this.#epoch++; this.#entries.clear(); }
  get entries() { return this.#entries.size; }
}
