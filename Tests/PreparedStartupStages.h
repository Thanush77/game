/* Diagnostic host policy only; never alters guest memory or native code. */
#ifndef JSNOW_PREPARED_STARTUP_STAGES_H
#define JSNOW_PREPARED_STARTUP_STAGES_H
#include "PreparedStartupObserverExpanded.h"
typedef struct {
    uint64_t prefix_address,anchor_address,ceiling,prefix_units,anchor_units;
    unsigned followup,prefix_hit,anchor_hit;
} JNStartupStages;
static inline int jn_startup_stages_begin(JNStartupStages *s,uint64_t prefix,uint64_t anchor,
                                         uint64_t ceiling,unsigned followup) {
    if(!s || !prefix || !anchor || prefix==anchor || !ceiling || ceiling>UINT64_C(18000000000) ||
       !followup || followup>1000000)return 0;
    *s=(JNStartupStages){.prefix_address=prefix,.anchor_address=anchor,.ceiling=ceiling,.followup=followup};
    jn_startup_observer_stop_at(prefix);return 1;
}
static inline unsigned jn_startup_stages_quota(const JNStartupStages *s,uint64_t units,unsigned requested) {
    if(!s || !requested || requested>JN_PREPARED_MAX_SLICE || units>=s->ceiling)return 0;
    uint64_t remaining=s->ceiling-units;
    if(s->anchor_hit) {
        if(units<s->anchor_units || units-s->anchor_units>=s->followup)return 0;
        uint64_t local=s->followup-(units-s->anchor_units);if(local<remaining)remaining=local;
    }
    return remaining<requested ? (unsigned)remaining:requested;
}
/* Call only after a completed slice. Traps occur before the instruction and
 * must preserve its original IP/state until ordinary execution resumes. */
static inline int jn_startup_stages_trap(JNStartupStages *s,uint64_t units,uint64_t ip,int status) {
    if(!s || !jn_startup_observer_target_reached() || status!=JN_PREPARED_BUDGET || units>s->ceiling)return 0;
    if(!s->prefix_hit) {
        if(ip!=s->prefix_address)return 0;
        s->prefix_hit=1;s->prefix_units=units;
        jn_startup_observer_stop_at(s->anchor_address);return 1;
    }
    if(s->anchor_hit || ip!=s->anchor_address || units<s->prefix_units)return 0;
    s->anchor_hit=1;s->anchor_units=units;jn_startup_observer_stop_at(0);return 1;
}
#endif
