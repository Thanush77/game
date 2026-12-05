#ifndef JN_PREPARED_TARGET_MEMBERSHIP_H
#define JN_PREPARED_TARGET_MEMBERSHIP_H
#include <stddef.h>
#include <stdint.h>

/* Prepared metadata is immutable for its owning process/image lifetime. Check
 * ordering once at admission; legacy unordered tables keep the exact linear
 * membership rule. Duplicates do not change membership. This never grants an
 * executable-page permission or admits an address absent from the table. */
static inline int jn_prepared_targets_sorted(const uint64_t *targets,size_t count) {
    for(size_t i=1;i<count;i++)if(targets[i]<targets[i-1])return 0;
    return 1;
}
static inline int jn_prepared_targets_contain(const uint64_t *targets,size_t count,uint64_t target,int sorted) {
    if(!sorted) {
        for(size_t i=0;i<count;i++)if(targets[i]==target)return 1;
        return 0;
    }
    size_t low=0,high=count;
    while(low<high) {
        size_t middle=low+(high-low)/2;
        if(targets[middle]<target)low=middle+1;
        else high=middle;
    }
    return low<count && targets[low]==target;
}
#endif
