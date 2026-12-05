#include "MRU32.h"
#include "SelectedPlan.h"
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <sys/resource.h>
#include <vector>

static volatile uint64_t sink=0;
extern "C" void jn_mru_specialized(const uint32_t *,size_t,uint32_t *);
extern "C" void jn_mru_high_word(const uint32_t *,size_t,uint32_t *);
extern "C" __attribute__((noinline)) void baseline_constant(const uint32_t *input,size_t count,uint32_t *output) {
    for(size_t i=0;i<count;++i) output[i]=(input[i]%3u)<<1u;
}
extern "C" __attribute__((noinline)) void baseline_variable(const uint32_t *input,size_t count,uint32_t *output,uint32_t d) {
    for(size_t i=0;i<count;++i) output[i]=(input[i]%d)<<1u;
}

int main(int argc,char **) {
    const JNMRU32Plan plan=SELECTED_PLAN;
    if(jn_mru32_validate(&plan,3,1)) return 1;
    std::vector<uint32_t> input(262144),out(input.size(),0x12345678),reference(input.size());
    uint32_t rng=0x7a3b2c1du;
    const uint32_t edges[]={0,1,2,3,4,5,6,7,0x7ffffffd,0x7ffffffe,0x7fffffff,
                           0x80000000,0x80000001,0xfffffffc,0xfffffffd,0xfffffffe,0xffffffff};
    for(size_t i=0;i<input.size();++i) {
        rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;
        input[i]=i<sizeof(edges)/sizeof(edges[0])?edges[i]:rng;
        reference[i]=(input[i]%3u)<<1u;
    }
    if(jn_mru32_run(&plan,3,1,input.data(),input.size(),out.data(),out.size()) || out!=reference) return 2;
    jn_mru_specialized(input.data(),input.size(),out.data());
    if(out!=reference) return 9;
    jn_mru_high_word(input.data(),input.size(),out.data());
    if(out!=reference)return 11;
    auto alias=input;
    if(jn_mru32_run(&plan,3,1,alias.data(),alias.size(),alias.data(),alias.size()) || alias!=reference) return 3;
    alias=input;jn_mru_specialized(alias.data(),alias.size(),alias.data());
    if(alias!=reference)return 10;
    alias=input;jn_mru_high_word(alias.data(),alias.size(),alias.data());
    if(alias!=reference)return 12;
    size_t rejected=0;
    for(unsigned field=0;field<6;++field) {
        JNMRU32Plan bad=plan;
        switch(field) {
            case 0:bad.abi=2;break;case 1:bad.operation=2;break;case 2:bad.divisor=0;break;
            case 3:bad.post_shift=32;break;case 4:bad.magic^=1;break;case 5:bad.shift=64;break;
        }
        std::fill(out.begin(),out.end(),0x12345678);
        if(jn_mru32_run(&bad,3,1,input.data(),input.size(),out.data(),out.size())!=JN_MRU_INVALID_PLAN ||
           !std::all_of(out.begin(),out.end(),[](uint32_t x){return x==0x12345678;})) return 4;
        ++rejected;
    }
    JNMRU32Plan weaker=plan;weaker.magic=1431655766;weaker.shift=32;
    if(jn_mru32_validate(&weaker,3,1)!=JN_MRU_INVALID_PLAN ||
       jn_mru32_validate(&plan,5,1)!=JN_MRU_INVALID_PLAN ||
       jn_mru32_validate(&plan,3,2)!=JN_MRU_INVALID_PLAN) return 5;
    rejected+=3;
    uint32_t small[8]={};const auto before=std::vector<uint32_t>(small,small+8);
    if(jn_mru32_run(&plan,3,1,small,4,small+1,4)!=JN_MRU_BAD_BUFFER ||
       jn_mru32_run(&plan,3,1,small,4,small,3)!=JN_MRU_BAD_BUFFER ||
       jn_mru32_run(&plan,3,1,nullptr,4,small,4)!=JN_MRU_BAD_BUFFER ||
       jn_mru32_run(&plan,3,1,small,4,nullptr,4)!=JN_MRU_BAD_BUFFER ||
       jn_mru32_run(&plan,3,1,small,0,small,0)!=JN_MRU_BAD_BUFFER ||
       jn_mru32_run(&plan,3,1,small,262145,small,262145)!=JN_MRU_BAD_BUFFER ||
       !std::equal(before.begin(),before.end(),small)) return 6;
    rejected+=6;
    std::cout<<"{\"referenceComparisons\":"<<input.size()<<",\"inPlaceComparisons\":"<<input.size()
             <<",\"rejectedControls\":"<<rejected<<",\"timings\":[";
    if(argc>1) {
        const size_t n=4096;const unsigned rounds=4096;
        bool comma=false;volatile uint32_t divisor=3;
        for(unsigned trial=0;trial<7;++trial) for(unsigned position=0;position<5;++position) {
            unsigned mode=(position+trial)%5;
            rusage cpu_start={},cpu_end={};getrusage(RUSAGE_SELF,&cpu_start);
            const auto start=std::chrono::steady_clock::now();
            for(unsigned round=0;round<rounds;++round) {
                if(mode==0) baseline_constant(input.data(),n,out.data());
                else if(mode==1) {
                    if(jn_mru32_run(&plan,3,1,input.data(),n,out.data(),n)) return 7;
                } else if(mode==2) baseline_variable(input.data(),n,out.data(),divisor);
                else if(mode==3) jn_mru_specialized(input.data(),n,out.data());
                else jn_mru_high_word(input.data(),n,out.data());
                sink+=out[(round*17)%n];
            }
            const auto elapsed=std::chrono::duration_cast<std::chrono::nanoseconds>(
                std::chrono::steady_clock::now()-start).count();
            getrusage(RUSAGE_SELF,&cpu_end);
            auto cpu_ns=[](const rusage &u){return int64_t(u.ru_utime.tv_sec+u.ru_stime.tv_sec)*1000000000+
                 int64_t(u.ru_utime.tv_usec+u.ru_stime.tv_usec)*1000;};
            if(!std::equal(out.begin(),out.begin()+n,reference.begin())) return 8;
            if(comma)std::cout<<",";comma=true;
            std::cout<<"{\"trial\":"<<trial<<",\"mode\":\""
                <<(mode==0?"compiler-constant":mode==1?"mru-guarded-batch":mode==2?"variable-divisor-context":mode==3?"mru-specialized":"mru-high-word")
                <<"\",\"values\":"<<(n*rounds)<<",\"elapsedNS\":"<<elapsed
                <<",\"macProcessCPUNS\":"<<(cpu_ns(cpu_end)-cpu_ns(cpu_start))<<"}";
        }
    }
    std::cout<<"],\"checksum\":"<<sink<<"}\n";
    return 0;
}
