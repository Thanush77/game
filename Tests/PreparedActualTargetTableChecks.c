#include "PreparedTargetMembership.h"
#include "ActualTargetTables.h"
#include <assert.h>
#include <stdio.h>
static int linear(const uint64_t *a,size_t count,uint64_t target) {
    for(size_t i=0;i<count;i++)if(a[i]==target)return 1;
    return 0;
}
int main(void) {
    size_t cases=0;
    assert(jn_prepared_targets_sorted(actual_returns,RETURN_COUNT));
    assert(jn_prepared_targets_sorted(actual_code,CODE_COUNT));
    for(size_t i=0;i<RETURN_COUNT;i++)for(unsigned delta=0;delta<2;delta++) {
        uint64_t target=actual_returns[i]+delta;
        assert(jn_prepared_targets_contain(actual_returns,RETURN_COUNT,target,1)==linear(actual_returns,RETURN_COUNT,target));cases++;
    }
    for(size_t i=0;i<CODE_COUNT;i+=127)for(unsigned delta=0;delta<2;delta++) {
        uint64_t target=actual_code[i]+delta;
        assert(jn_prepared_targets_contain(actual_code,CODE_COUNT,target,1)==linear(actual_code,CODE_COUNT,target));cases++;
    }
    const uint64_t edge[]={0,UINT64_MAX,actual_code[0]-1,actual_code[CODE_COUNT-1]+1};
    for(size_t i=0;i<4;i++) {
        assert(jn_prepared_targets_contain(actual_code,CODE_COUNT,edge[i],1)==linear(actual_code,CODE_COUNT,edge[i]));cases++;
    }
    printf("{\"actualTableMembershipCases\":%zu,\"returnTargets\":%zu,\"codeTargets\":%zu,\"gameExecuted\":false}\n",cases,(size_t)RETURN_COUNT,(size_t)CODE_COUNT);
    return 0;
}
