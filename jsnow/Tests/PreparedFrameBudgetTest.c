#include "../Graphics/PreparedFrameBudget.h"
#include <assert.h>

int main(void) {
    JNPreparedFrameBudget budget={0};
    jn_prepared_budget_update(&budget,120,120,0,0,0);
    assert(budget.effectiveFPS==120);
    // Heat responses are immediate, including when the game requests uncapped
    // rendering. Recovery needs uninterrupted headroom, not accumulated time.
    jn_prepared_budget_update(&budget,120,120,1,0,10);
    assert(budget.effectiveFPS==60 && budget.reductions==1);
    jn_prepared_budget_update(&budget,120,120,0,0,11);
    jn_prepared_budget_update(&budget,120,120,0,0,40.999);
    assert(budget.effectiveFPS==60);
    jn_prepared_budget_update(&budget,120,120,1,0,41);
    jn_prepared_budget_update(&budget,120,120,0,0,42);
    jn_prepared_budget_update(&budget,120,120,0,0,71.999);
    assert(budget.effectiveFPS==60);
    jn_prepared_budget_update(&budget,120,120,0,0,72);
    assert(budget.effectiveFPS==120 && budget.recoveries==1);
    jn_prepared_budget_update(&budget,120,120,2,0,73);
    assert(budget.effectiveFPS==30);
    jn_prepared_budget_update(&budget,120,120,3,0,74);
    assert(budget.effectiveFPS==15);
    jn_prepared_budget_update(&budget,120,120,0,1,75);
    jn_prepared_budget_update(&budget,120,120,0,1,105);
    assert(budget.effectiveFPS==60);
    // A changed candidate restarts recovery; so does a backwards clock.
    jn_prepared_budget_update(&budget,120,120,0,0,106);
    jn_prepared_budget_update(&budget,120,90,0,0,130);
    jn_prepared_budget_update(&budget,120,90,0,0,159.999);
    assert(budget.effectiveFPS==60);
    jn_prepared_budget_update(&budget,120,90,0,0,120);
    jn_prepared_budget_update(&budget,120,90,0,0,150);
    assert(budget.effectiveFPS==90);
    jn_prepared_budget_update(&budget,60,120,0,0,151);
    assert(budget.effectiveFPS==60 && budget.requestedFPS==120);
    jn_prepared_budget_update(&budget,60,24,0,0,152);
    assert(budget.effectiveFPS==24);
    jn_prepared_budget_update(&budget,60,120,99,0,153);
    assert(budget.effectiveFPS==15);
    assert(jn_prepared_budget_target(0,0,0,0)==1);
    return 0;
}
