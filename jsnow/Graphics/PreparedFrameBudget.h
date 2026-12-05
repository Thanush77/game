#ifndef JSNOW_PREPARED_FRAME_BUDGET_H
#define JSNOW_PREPARED_FRAME_BUDGET_H

/* Policy, not a thermal/performance measurement. Thermal values match
 * NSProcessInfoThermalState: nominal=0, fair=1, serious=2, critical=3.
 * Call with monotonic seconds while holding the presenter's state lock. */
typedef struct {
    unsigned screenFPS, requestedFPS, effectiveFPS;
    unsigned recoveryFPS, reductions, recoveries;
    int thermalState, lowPower;
    double recoverySince;
} JNPreparedFrameBudget;

static inline unsigned jn_prepared_budget_target(unsigned screen, unsigned request,
                                                int thermal, int lowPower) {
    unsigned target=screen<request ? screen:request;
    if(target>120)target=120;
    if(!target)target=1;
    unsigned ceiling=thermal==0 ? 120U:thermal==1 ? 60U:thermal==2 ? 30U:15U;
    if(lowPower && ceiling>60)ceiling=60;
    return target<ceiling ? target:ceiling;
}

static inline void jn_prepared_budget_update(JNPreparedFrameBudget *budget,
                                            unsigned screen, unsigned request,
                                            int thermal, int lowPower, double now) {
    unsigned target=jn_prepared_budget_target(screen,request,thermal,lowPower);
    budget->screenFPS=screen;budget->requestedFPS=request;
    budget->thermalState=thermal;budget->lowPower=lowPower!=0;
    if(!budget->effectiveFPS) {
        budget->effectiveFPS=target;budget->recoveryFPS=0;
    } else if(target<budget->effectiveFPS) {
        budget->effectiveFPS=target;budget->reductions++;budget->recoveryFPS=0;
    } else if(target==budget->effectiveFPS) {
        budget->recoveryFPS=0;
    } else if(budget->recoveryFPS!=target || now<budget->recoverySince) {
        budget->recoveryFPS=target;budget->recoverySince=now;
    } else if(now-budget->recoverySince>=30.0) {
        budget->effectiveFPS=target;budget->recoveries++;budget->recoveryFPS=0;
    }
}
#endif
