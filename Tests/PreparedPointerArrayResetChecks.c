/* Exact captured null-array path versus unpatched Intel instructions.
 * Memory, stack and guard hooks are owned fixture scaffolding. They do not
 * qualify the full core, nonnull allocator/TLS paths, or GTA gameplay. */
#include "PreparedPE.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#include "CapturedPointerArrayResetInputs.h"

#define START UINT64_C(0x140746c34)
#define LOOP UINT64_C(0x140001010)
#define FOOTER UINT64_C(0x14000101c)
#define HELPER UINT64_C(0x140001318)
#define BOUNDARY UINT64_C(0x140001324)
#define POINTER UINT64_C(0x142e7e488)
#define COUNT UINT64_C(0x142e7e490)
#define FLAG UINT64_C(0x142e7819d)
#define RETURN UINT64_C(0x7ffd00000000)
#define PAGE 4096U
#define STACK_SLOT 3080U
#define ARITH (1U|4U|16U|64U|128U|2048U)

int captured_pointer_array_reset_execute(JNPreparedCPU *);
int captured_pointer_array_reset_cmp_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void);
_Static_assert(offsetof(JNPreparedCPU,reg)==0 && offsetof(JNPreparedCPU,xmm)==160 &&
               offsetof(JNPreparedCPU,mxcsr)==416 && offsetof(JNPreparedCPU,flags)==424,"assembly ABI");
_Static_assert(sizeof(original_code)==108 && sizeof(helper_code)==54 &&
               sizeof(loop_thunk)==5 && sizeof(footer_thunk)==5,"original capture sizes");
_Static_assert(sizeof(original_mapped_prefix)>0 && sizeof(original_mapped_prefix)<=108,"old prefix");

static const uint64_t null_path[]={START,START+5,START+6,START+10,START+17,START+19,START+21,START+24,
    START+65,START+72,FOOTER,HELPER,HELPER+4,HELPER+7,HELPER+10,HELPER+49,HELPER+53,
    START+77,START+82,START+89,START+95,START+102,START+106,START+107};
static uint8_t live_main[108],live_helper[54],live_loop[5],live_footer[5];
static struct {uint64_t address;size_t bytes;uint8_t *live;const uint8_t *original;} segments[]={
    {START,108,live_main,original_code},{HELPER,54,live_helper,helper_code},
    {LOOP,5,live_loop,loop_thunk},{FOOTER,5,live_footer,footer_thunk}};
static uint8_t *global_page,*flag_page,*main_page,*helper_page;
static _Alignas(16) uint8_t stack_bytes[4096],array_bytes[128];
static unsigned reason,done,executed,quota,executable,stack_read,stack_write;
static uint64_t stopped_at,deny_execute_at,deny_read_at,deny_write_at;
static size_t stack_low,stack_limit,array_limit,read_limit[3],write_limit[3];

static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
static int contains(uint64_t at,size_t n,uint64_t lo,size_t bytes){
    return (!n || at<=UINT64_MAX-(n-1)) && at>=lo && at-lo<=bytes && n<=bytes-(size_t)(at-lo);
}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t target){(void)c;reason=why;stopped_at=target;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(executed<=quota&&n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!executable||at==deny_execute_at)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    for(unsigned i=0;i<4;i++)if(contains(at,n,segments[i].address,segments[i].bytes)){
        if(memcmp(segments[i].live+(size_t)(at-segments[i].address),expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
        return 1;
    }
    return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    if((write?c->ip==deny_write_at:c->ip==deny_read_at))goto denied;
    if((write?stack_write:stack_read)&&stack_low<=stack_limit&&
       contains(at,n,(uintptr_t)stack_bytes+stack_low,stack_limit-stack_low))return (uint8_t *)(uintptr_t)at;
    const uint64_t addresses[]={POINTER,COUNT,FLAG};
    for(unsigned i=0;i<3;i++)if(contains(at,n,addresses[i],write?write_limit[i]:read_limit[i]))return (uint8_t *)(uintptr_t)at;
    if(!write&&contains(at,n,(uintptr_t)array_bytes,array_limit))return (uint8_t *)(uintptr_t)at;
denied:
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_push(JNPreparedCPU *c,uint64_t value){
    if(c->reg[4]<8)return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[4]);
    uint8_t *p=jn_prepared_memory(c,c->reg[4]-8,8,1);if(!p)return 0;
    put(p,value,8);c->reg[4]-=8;return 1;
}
int jn_prepared_stack_pop(JNPreparedCPU *c,unsigned r){
    uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;
    uint64_t v=get(p,8);c->reg[4]+=8;c->reg[r]=v;return 1;
}
int jn_prepared_stack_call(JNPreparedCPU *c,uint64_t target,uint64_t returned){
    if(!jn_prepared_stack_push(c,returned))return 0;c->ip=target;return 1;
}
int jn_prepared_stack_return(JNPreparedCPU *c){
    uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;
    uint64_t target=get(p,8);
    if(target!=RETURN&&target!=START+77&&target!=START+49)return jn_prepared_stop(c,JN_PREPARED_ABI,target);
    c->ip=target;c->reg[4]+=8;if(target==RETURN)done=1;return 1;
}

static unsigned parity(uint64_t v){unsigned p=0;for(unsigned i=0;i<8;i++)p^=(unsigned)(v>>i)&1U;return !p;}
/* Independent unsigned arithmetic flag oracle; no prepared helpers used. */
static uint64_t arithmetic(JNPreparedCPU *c,uint64_t a,uint64_t b,unsigned bits,int sub){
    uint64_t mask=bits==64?UINT64_MAX:((UINT64_C(1)<<bits)-1),sign=UINT64_C(1)<<(bits-1);
    a&=mask;b&=mask;uint64_t r=(sub?a-b:a+b)&mask;unsigned f=0;
    if(sub?a<b:r<a)f|=1;if(parity(r))f|=4;if((a^b^r)&16)f|=16;
    if(!r)f|=64;if(r&sign)f|=128;
    if((sub?(a^b)&(a^r):~(a^b)&(a^r))&sign)f|=2048;
    c->flags=(c->flags&~ARITH)|f;return r;
}
static void logical(JNPreparedCPU *c,uint64_t value){
    c->flags=(c->flags&~(ARITH&~16U))|(parity(value)?4U:0U)|(!value?64U:0U)|((value>>63)?128U:0U);
}
static void unchanged(const JNPreparedCPU *a,const JNPreparedCPU *b){
    assert(!memcmp(a->xmm,b->xmm,sizeof(a->xmm))&&a->mxcsr==b->mxcsr&&a->x87_control==b->x87_control);
    assert(a->gs_base==b->gs_base&&a->context==b->context&&a->data==b->data&&a->aux==b->aux);
    assert(a->data_address==b->data_address&&a->aux_address==b->aux_address&&a->data_bytes==b->data_bytes&&a->aux_bytes==b->aux_bytes);
}
static JNPreparedCPU setup(unsigned variant,unsigned placement,unsigned flags){
    JNPreparedCPU c={0};const unsigned bits[]={1,4,16,64,128,2048};
    for(unsigned i=0;i<16;i++){
        c.reg[i]=UINT64_C(0xba11730000000000)+((uint64_t)variant<<32)+variant*37+i;
        for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*17+j+variant);
    }
    for(unsigned i=0;i<PAGE;i++){global_page[i]=(uint8_t)(i*31+variant);flag_page[i]=(uint8_t)(i*19+variant);}
    memset(stack_bytes,0x53,sizeof(stack_bytes));memset(array_bytes,0x67,sizeof(array_bytes));
    c.ip=START;c.reg[4]=(uintptr_t)(stack_bytes+STACK_SLOT+placement*16);put((void *)(uintptr_t)c.reg[4],RETURN,8);
    put((void *)(uintptr_t)POINTER,0,8);put((void *)(uintptr_t)COUNT,(uint32_t)(variant<<16),4);put((void *)(uintptr_t)FLAG,variant,1);
    c.flags=0x202;for(unsigned i=0;i<6;i++)if(flags&(1U<<i))c.flags|=bits[i];
    c.mxcsr=0x1f80|(variant&63);c.x87_control=0x37f;
    for(unsigned i=0;i<4;i++)memcpy(segments[i].live,segments[i].original,segments[i].bytes);
    reason=done=executed=0;stopped_at=deny_execute_at=deny_read_at=deny_write_at=0;
    quota=1000;executable=stack_read=stack_write=1;stack_low=0;stack_limit=sizeof(stack_bytes);array_limit=sizeof(array_bytes);
    read_limit[0]=write_limit[0]=8;read_limit[1]=write_limit[1]=4;read_limit[2]=write_limit[2]=1;return c;
}
static void execute(JNPreparedCPU *c){
    for(unsigned i=0;i<128&&!done&&!reason&&c->ip!=BOUNDARY;i++)(void)captured_pointer_array_reset_execute(c);
    assert(done||reason||c->ip==BOUNDARY);
}
static void raw_code_unchanged(void){
    assert(!memcmp(main_page+(START&(PAGE-1)),original_code,sizeof(original_code)));
    assert(!memcmp(helper_page+(HELPER&(PAGE-1)),helper_code,sizeof(helper_code)));
    assert(!memcmp(helper_page+(LOOP&(PAGE-1)),loop_thunk,sizeof(loop_thunk)));
    assert(!memcmp(helper_page+(FOOTER&(PAGE-1)),footer_thunk,sizeof(footer_thunk)));
}
/* Prefix effects include successful stores before a later failed instruction. */
static unsigned null_prefix(JNPreparedCPU *c,unsigned count,uint8_t *s,uint8_t *g,uint8_t *f){
    unsigned defined=UINT32_MAX;uint64_t initial_sp=c->reg[4];
    for(unsigned i=0;i<count;i++)switch(i){
    case 0:put(s+(size_t)(initial_sp-(uintptr_t)stack_bytes)+8,c->reg[3],8);break;
    case 1:c->reg[4]-=8;put(s+(size_t)(c->reg[4]-(uintptr_t)stack_bytes),c->reg[7],8);break;
    case 2:c->reg[4]=arithmetic(c,c->reg[4],32,64,1);defined=UINT32_MAX;break;
    case 3:c->reg[2]=(uint16_t)get(g+(COUNT&(PAGE-1)),2);break;
    case 4:c->reg[7]=0;logical(c,0);defined=~16U;break;
    case 5:c->reg[3]=0;break;
    case 6:(void)arithmetic(c,(uint16_t)c->reg[7],(uint16_t)c->reg[2],16,1);defined=UINT32_MAX;break;
    case 7:assert(!(c->flags&1));break;
    case 8:c->reg[1]=get(g+(POINTER&(PAGE-1)),8);assert(!c->reg[1]);break;
    case 9:c->reg[4]-=8;put(s+(size_t)(c->reg[4]-(uintptr_t)stack_bytes),START+77,8);break;
    case 10:break;
    case 11:c->reg[4]=arithmetic(c,c->reg[4],40,64,1);defined=UINT32_MAX;break;
    case 12:c->reg[8]=c->reg[1];break;
    case 13:logical(c,c->reg[1]);defined=~16U;break;
    case 14:assert(c->flags&64);break;
    case 15:c->reg[4]=arithmetic(c,c->reg[4],40,64,0);defined=UINT32_MAX;break;
    case 16:assert(get(s+(size_t)(c->reg[4]-(uintptr_t)stack_bytes),8)==START+77);c->reg[4]+=8;break;
    case 17:c->reg[3]=get(s+(size_t)(c->reg[4]-(uintptr_t)stack_bytes)+48,8);break;
    case 18:put(g+(POINTER&(PAGE-1)),c->reg[7],8);break;
    case 19:put(g+(COUNT&(PAGE-1)),c->reg[7],4);break;
    case 20:put(f+(FLAG&(PAGE-1)),c->reg[7],1);break;
    case 21:c->reg[4]=arithmetic(c,c->reg[4],32,64,0);defined=UINT32_MAX;break;
    case 22:c->reg[7]=get(s+(size_t)(c->reg[4]-(uintptr_t)stack_bytes),8);c->reg[4]+=8;break;
    case 23:assert(get(s+(size_t)(c->reg[4]-(uintptr_t)stack_bytes),8)==RETURN);c->reg[4]+=8;break;
    default:assert(0);
    }
    c->ip=count==24?RETURN:null_path[count];return defined;
}
static void rejected(JNPreparedCPU c,unsigned status,unsigned completed,uint64_t target){
    JNPreparedCPU before=c,expected=c;uint8_t s[4096],g[PAGE],f[PAGE],a[sizeof(array_bytes)];
    memcpy(s,stack_bytes,sizeof(s));memcpy(g,global_page,PAGE);memcpy(f,flag_page,PAGE);memcpy(a,array_bytes,sizeof(a));
    unsigned defined=null_prefix(&expected,completed,s,g,f);execute(&c);
    if(reason!=status||executed!=completed||c.ip!=expected.ip||stopped_at!=target)
        fprintf(stderr,"reject reason%u/%u count%u/%u ip%llx/%llx target%llx/%llx\n",reason,status,executed,completed,
            (unsigned long long)c.ip,(unsigned long long)expected.ip,(unsigned long long)stopped_at,(unsigned long long)target);
    assert(reason==status&&!done&&executed==completed&&c.ip==expected.ip&&stopped_at==target);
    assert(!memcmp(c.reg,expected.reg,sizeof(c.reg))&&((c.flags^expected.flags)&defined)==0);unchanged(&c,&before);
    assert(!memcmp(s,stack_bytes,sizeof(s))&&!memcmp(g,global_page,PAGE)&&!memcmp(f,flag_page,PAGE)&&!memcmp(a,array_bytes,sizeof(a)));
}
static void isolated_rejected(JNPreparedCPU c,unsigned status,uint64_t target){
    JNPreparedCPU before=c;uint8_t s[4096],g[PAGE],f[PAGE];
    memcpy(s,stack_bytes,sizeof(s));memcpy(g,global_page,PAGE);memcpy(f,flag_page,PAGE);execute(&c);
    assert(reason==status&&!done&&!executed&&c.ip==before.ip&&stopped_at==target);
    assert(!memcmp(c.reg,before.reg,sizeof(c.reg))&&c.flags==before.flags);unchanged(&c,&before);
    assert(!memcmp(s,stack_bytes,sizeof(s))&&!memcmp(g,global_page,PAGE)&&!memcmp(f,flag_page,PAGE));
}
static void compare_native(JNPreparedCPU before){
    uint8_t old_s[4096],old_g[PAGE],old_f[PAGE],expected_s[4096],expected_g[PAGE],expected_f[PAGE];
    memcpy(old_s,stack_bytes,sizeof(old_s));memcpy(old_g,global_page,PAGE);memcpy(old_f,flag_page,PAGE);
    put((void *)(uintptr_t)before.reg[4],(uintptr_t)jn_owned_initializer_return,8);
    jn_owned_native_input=before;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));
    jn_owned_native_kind=0;jn_owned_native_entry=START;
    uint32_t csr_before,csr_after;__asm__ volatile("stmxcsr %0":"=m"(csr_before));
    jn_owned_initializer_enter();__asm__ volatile("stmxcsr %0":"=m"(csr_after));
    assert(csr_before==csr_after&&jn_owned_native_kind==1);JNPreparedCPU native=jn_owned_native_output;
    uint32_t flags=(uint32_t)jn_owned_native_flags;
    memcpy(expected_s,stack_bytes,sizeof(expected_s));memcpy(expected_g,global_page,PAGE);memcpy(expected_f,flag_page,PAGE);
    put(expected_s+(size_t)(before.reg[4]-(uintptr_t)stack_bytes),RETURN,8);
    memcpy(stack_bytes,old_s,sizeof(old_s));memcpy(global_page,old_g,PAGE);memcpy(flag_page,old_f,PAGE);
    JNPreparedCPU math=before;assert(null_prefix(&math,24,old_s,old_g,old_f)==UINT32_MAX);
    assert(!memcmp(old_s,expected_s,sizeof(old_s))&&!memcmp(old_g,expected_g,PAGE)&&!memcmp(old_f,expected_f,PAGE));
    assert(!memcmp(native.reg,math.reg,sizeof(math.reg))&&flags==math.flags);
    JNPreparedCPU actual=before;quota=24;execute(&actual);
    assert(!reason&&done&&executed==24&&actual.ip==RETURN);
    assert(!memcmp(actual.reg,native.reg,sizeof(actual.reg))&&!memcmp(actual.xmm,native.xmm,sizeof(actual.xmm)));
    /* Final ADD RSP defines all six arithmetic flags, including AF. */
    assert(actual.flags==flags&&actual.mxcsr==native.mxcsr);unchanged(&actual,&before);
    assert(!memcmp(stack_bytes,expected_s,sizeof(expected_s))&&!memcmp(global_page,expected_g,PAGE)&&!memcmp(flag_page,expected_f,PAGE));
    raw_code_unchanged();
}
static void *owned_page(uint64_t address,int code){
    uint64_t lo=address&~(uint64_t)(PAGE-1);
    void *p=mmap((void *)(uintptr_t)lo,PAGE,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
    if(p==MAP_FAILED||(uintptr_t)p!=lo){
        fprintf(stderr,"exact owned Intel %s mapping unavailable at %llx\n",code?"code":"data",(unsigned long long)lo);
        if(p!=MAP_FAILED)assert(!munmap(p,PAGE));return NULL;
    }
    memset(p,code?0xcc:0,PAGE);return p;
}
static unsigned cmp_oracle(void){
    const uint16_t values[]={0,1,2,15,16,127,128,255,256,0x7ffe,0x7fff,0x8000,0x8001,0xfff0,0xfffe,0xffff};
    unsigned cases=0;
    for(unsigned a=0;a<16;a++)for(unsigned b=0;b<16;b++)for(unsigned flags=0;flags<64;flags++)for(unsigned upper=0;upper<4;upper++){
        JNPreparedCPU c=setup(upper,0,flags);c.ip=START+21;
        c.reg[7]=(UINT64_C(0xdeadbeef10203000)+((uint64_t)upper<<40))&~UINT64_C(0xffff);c.reg[7]|=values[a];
        c.reg[2]=(UINT64_C(0x9182736450607000)+((uint64_t)upper<<44))&~UINT64_C(0xffff);c.reg[2]|=values[b];
        JNPreparedCPU before=c,math=c;uint64_t di=c.reg[7],dx=c.reg[2],native_flags,initial=c.flags;
        __asm__ volatile("pushq %3;popfq;.byte 0x66,0x3b,0xfa;pushfq;popq %0"
            :"=&r"(native_flags),"+D"(di),"+d"(dx):"r"(initial):"cc","memory");
        (void)arithmetic(&math,di,dx,16,1);
        assert(di==before.reg[7]&&dx==before.reg[2]&&(uint32_t)native_flags==math.flags);
        quota=1;assert(captured_pointer_array_reset_cmp_execute(&c));
        assert(!reason&&!done&&executed==1&&c.ip==START+24&&c.flags==(uint32_t)native_flags);
        assert(!memcmp(c.reg,before.reg,sizeof(c.reg)));unchanged(&c,&before);cases++;
    }
    return cases;
}
static unsigned boundaries(void){
    unsigned cases=0;
    /* No callback result is supplied: nonnull inputs stop at original TLS path. */
    for(unsigned count=0;count<=8;count++)for(unsigned element=0;element<2;element++){
        if(!count&&element)continue;
        JNPreparedCPU c=setup(3,0,63),before=c;
        put((void *)(uintptr_t)POINTER,(uintptr_t)array_bytes,8);put((void *)(uintptr_t)COUNT,count,4);
        memset(array_bytes,0,sizeof(array_bytes));uint64_t value=UINT64_C(0x123456789000);
        if(element)put(array_bytes,value,8);
        uint8_t s[4096],g[PAGE],f[PAGE],a[sizeof(array_bytes)];memcpy(s,stack_bytes,sizeof(s));
        memcpy(g,global_page,PAGE);memcpy(f,flag_page,PAGE);memcpy(a,array_bytes,sizeof(a));
        put(s+STACK_SLOT+8,before.reg[3],8);put(s+STACK_SLOT-8,before.reg[7],8);
        put(s+STACK_SLOT-48,START+(element?49:77),8);execute(&c);
        assert(!reason&&!done&&c.ip==BOUNDARY&&executed==(element?19:15+9*count));
        assert(c.reg[4]==before.reg[4]-88&&c.reg[1]==(element?value:(uintptr_t)array_bytes)&&c.reg[8]==c.reg[1]);
        assert(c.reg[3]==(element?0:count)&&c.reg[7]==0&&c.reg[2]==count);
        assert(c.reg[0]==(element?(uintptr_t)array_bytes:count?count:before.reg[0]));
        JNPreparedCPU math=before;logical(&math,c.reg[1]);assert(((c.flags^math.flags)&~16U)==0);
        for(unsigned r=5;r<16;r++)if(r!=7&&r!=8)assert(c.reg[r]==before.reg[r]);unchanged(&c,&before);
        assert(!memcmp(s,stack_bytes,sizeof(s))&&!memcmp(g,global_page,PAGE)&&!memcmp(f,flag_page,PAGE)&&!memcmp(a,array_bytes,sizeof(a)));cases++;
    }
    return cases;
}
int main(void){
    assert(sysconf(_SC_PAGESIZE)==PAGE);
    /* Hints cannot replace pre-existing mappings. No MAP_FIXED or code patch. */
    main_page=owned_page(START,1);helper_page=owned_page(HELPER,1);
    global_page=owned_page(POINTER,0);flag_page=owned_page(FLAG,0);
    if(!main_page||!helper_page||!global_page||!flag_page)return 1;
    memcpy(main_page+(START&(PAGE-1)),original_code,sizeof(original_code));
    memcpy(helper_page+(HELPER&(PAGE-1)),helper_code,sizeof(helper_code));
    memcpy(helper_page+(LOOP&(PAGE-1)),loop_thunk,sizeof(loop_thunk));
    memcpy(helper_page+(FOOTER&(PAGE-1)),footer_thunk,sizeof(footer_thunk));
    assert(!mprotect(main_page,PAGE,PROT_READ|PROT_EXEC)&&!mprotect(helper_page,PAGE,PROT_READ|PROT_EXEC));
    unsigned native_cases=0,rejections=0;
    for(unsigned flags=0;flags<64;flags++)for(unsigned variant=0;variant<16;variant++)for(unsigned placement=0;placement<8;placement++){
        compare_native(setup(variant,placement,flags));native_cases++;
    }
    JNPreparedCPU c=setup(0,0,0);memcpy(c.reg,captured_reg,sizeof(captured_reg));memcpy(c.xmm,captured_xmm,sizeof(captured_xmm));
    c.reg[4]=(uintptr_t)(stack_bytes+STACK_SLOT);c.flags=captured_flags;
    assert(captured_stack_offset<=STACK_SLOT&&sizeof(captured_stack)<=sizeof(stack_bytes)-(STACK_SLOT-captured_stack_offset));
    memcpy(stack_bytes+STACK_SLOT-captured_stack_offset,captured_stack,sizeof(captured_stack));
    assert(get(stack_bytes+STACK_SLOT,8)==captured_return);put(stack_bytes+STACK_SLOT,RETURN,8);
    assert(!memcmp((void *)(uintptr_t)POINTER,captured_pointer,8)&&!memcmp((void *)(uintptr_t)COUNT,captured_count,4)&&!memcmp((void *)(uintptr_t)FLAG,captured_flag,1));
    compare_native(c);native_cases++;
    unsigned cmp_cases=cmp_oracle(),handoffs=boundaries();
    c=setup(1,0,63);executable=0;rejected(c,JN_PREPARED_ACCESS,0,START);rejections++;
    c=setup(1,0,63);assert(original_mapped_prefix[0]!=original_code[0]);
    memcpy(live_main,original_mapped_prefix,sizeof(original_mapped_prefix));rejected(c,JN_PREPARED_CODE_CHANGED,0,START);rejections++;
    for(unsigned i=0;i<24;i++){
        c=setup(1,0,63);deny_execute_at=null_path[i];rejected(c,JN_PREPARED_ACCESS,i,null_path[i]);rejections++;
        c=setup(1,0,63);for(unsigned j=0;j<4;j++)if(contains(null_path[i],1,segments[j].address,segments[j].bytes))segments[j].live[null_path[i]-segments[j].address]^=1;
        rejected(c,JN_PREPARED_CODE_CHANGED,i,null_path[i]);rejections++;
        c=setup(1,0,63);quota=i;rejected(c,JN_PREPARED_BUDGET,i,null_path[i]);rejections++;
    }
    const unsigned read_steps[]={3,8,16,17,22,23},write_steps[]={0,1,9,18,19,20};
    for(unsigned i=0;i<6;i++){
        c=setup(1,0,63);unsigned step=read_steps[i];deny_read_at=null_path[step];
        uint64_t targets[]={COUNT,POINTER,c.reg[4]-48,c.reg[4]+8,c.reg[4]-8,c.reg[4]};
        rejected(c,JN_PREPARED_ACCESS,step,targets[i]);rejections++;
        c=setup(1,0,63);step=write_steps[i];deny_write_at=null_path[step];
        uint64_t writes[]={c.reg[4]+8,c.reg[4]-8,c.reg[4]-48,POINTER,COUNT,FLAG};
        rejected(c,JN_PREPARED_ACCESS,step,writes[i]);rejections++;
    }
    for(unsigned i=0;i<8;i++){c=setup(1,0,63);write_limit[0]=i;rejected(c,JN_PREPARED_ACCESS,18,POINTER);rejections++;}
    for(unsigned i=0;i<4;i++){c=setup(1,0,63);write_limit[1]=i;rejected(c,JN_PREPARED_ACCESS,19,COUNT);rejections++;}
    c=setup(1,0,63);write_limit[2]=0;rejected(c,JN_PREPARED_ACCESS,20,FLAG);rejections++;
    for(unsigned i=0;i<2;i++){c=setup(1,0,63);read_limit[1]=i;rejected(c,JN_PREPARED_ACCESS,3,COUNT);rejections++;}
    for(unsigned i=0;i<8;i++){c=setup(1,0,63);read_limit[0]=i;rejected(c,JN_PREPARED_ACCESS,8,POINTER);rejections++;}
    c=setup(1,0,63);stack_limit=STACK_SLOT+15;rejected(c,JN_PREPARED_ACCESS,0,c.reg[4]+8);rejections++;
    c=setup(1,0,63);stack_low=STACK_SLOT-7;rejected(c,JN_PREPARED_ACCESS,1,c.reg[4]-8);rejections++;
    c=setup(1,0,63);stack_low=STACK_SLOT-47;rejected(c,JN_PREPARED_ACCESS,9,c.reg[4]-48);rejections++;
    c=setup(1,0,63);uint64_t bad=START+1;put(stack_bytes+STACK_SLOT,bad,8);rejected(c,JN_PREPARED_ABI,23,bad);rejections++;
    for(unsigned i=0;i<2;i++){c=setup(1,0,63);c.ip=START+(i?108:1);isolated_rejected(c,JN_PREPARED_UNSUPPORTED,c.ip);rejections++;}
    for(unsigned i=0;i<2;i++){c=setup(1,0,63);c.reg[4]=i?UINT64_MAX-3:0;isolated_rejected(c,JN_PREPARED_ACCESS,c.reg[4]+8);rejections++;}
    for(unsigned i=0;i<2;i++){c=setup(1,0,63);c.ip=START+(i?72:5);c.reg[4]=4;isolated_rejected(c,JN_PREPARED_ACCESS,4);rejections++;}
    for(unsigned i=0;i<3;i++){
        c=setup(1,0,63);c.ip=START+35;c.reg[0]=(uintptr_t)array_bytes;c.reg[1]=1;array_limit=15;
        if(i==1)c.reg[0]=UINT64_MAX-3;if(i==2)c.reg[1]=UINT64_MAX;
        isolated_rejected(c,JN_PREPARED_ACCESS,c.reg[0]+c.reg[1]*8);rejections++;
    }
    assert(native_cases==8193&&cmp_cases==65536&&handoffs==17&&rejections==122);raw_code_unchanged();
    assert(!munmap(main_page,PAGE)&&!munmap(helper_page,PAGE)&&!munmap(global_page,PAGE)&&!munmap(flag_page,PAGE));
    printf("{\"originalIntelReturnCases\":%u,\"isolatedWordCmpIntelCases\":%u,\"boundedNonNullHandoffs\":%u,\"checkedRejections\":%u,\"originalBodyInstructions\":28,\"nullPathInstructions\":24,\"gameplay\":false}\n",native_cases,cmp_cases,handoffs,rejections);
}
