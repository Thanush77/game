static unsigned band_plan_cases;
static void plan_case(uint64_t base,uint64_t size,uint64_t stop,unsigned expected){
    uint64_t addresses[32];size_t sizes[32];
    memset(addresses,0x5a,sizeof(addresses));memset(sizes,0x5a,sizeof(sizes));
    unsigned count=jn_code_band_plan(base,size,stop,addresses,sizes);assert(count==expected);
    if(count){
        uint64_t page=(stop-base)&~UINT64_C(4095),offset=page>32768?page-32768:0;size_t bytes=0;
        for(unsigned i=0;i<count;i++){
            assert(addresses[i]==base+offset+4096*i&&sizes[i]>0&&sizes[i]<=4096);
            assert(addresses[i]>=base&&addresses[i]-base<size&&sizes[i]<=size-(addresses[i]-base));bytes+=sizes[i];
        }
        assert(bytes<=131072);
    }else{
        const uint64_t unchanged=UINT64_C(0x5a5a5a5a5a5a5a5a);
        for(unsigned i=0;i<32;i++){assert(addresses[i]==unchanged);assert(sizes[i]==(size_t)unchanged);}
    }
    band_plan_cases++;
}
static void band_checks(JNPreparedSession *session){
    uint64_t base=UINT64_C(0x140000000);
    plan_case(base,0,base,0);plan_case(base+1,4096,base+1,0);
    plan_case(UINT64_MAX-4095,8192,UINT64_MAX-4095,0);
    plan_case(base,4096,base-1,0);plan_case(base,4096,base+4096,0);
    plan_case(base,1,base,1);plan_case(base,4096,base+4095,1);
    plan_case(base,4097,base+4096,2);plan_case(base,0x4000000,base+0xfa564,32);
    plan_case(base,0x4000000,base,32);plan_case(base,0x20000,base+0x1ffff,9);
    uint64_t addresses[32];size_t sizes[32];
    assert(!jn_code_band_plan(base,4096,base,NULL,sizes));band_plan_cases++;
    assert(!jn_code_band_plan(base,4096,base,addresses,NULL));band_plan_cases++;
    JNPreparedCPU cpu=session->cpu;JNPreparedResult result=session->result;
    JNPreparedGuestSnapshot before={0},after={0};assert(jn_prepared_session_inspect(session,&before));
    assert(jn_code_band_print(&session->cpu,TEST_CODE));putchar('\n');
    assert(!memcmp(&cpu,&session->cpu,sizeof(cpu))&&!memcmp(&result,&session->result,sizeof(result)));
    assert(jn_prepared_session_inspect(session,&after)&&!memcmp(&before,&after,sizeof(before)));
    printf("{\"bandPlanCases\":%u,\"maximumSelectedBytes\":131072,\"copies\":2,\"wholeCpuResultAndSnapshotUnchanged\":true}\n",band_plan_cases);
}
