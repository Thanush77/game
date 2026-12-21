// The shared skeleton's input contract, not GTA/Witcher title qualification.
#include "pg_sim.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <limits>
#include <vector>

struct Fixture {
    std::vector<float> ground = std::vector<float>(41*41,0);
    float triangles[18] = {-4000,-4000,0, 4000,-4000,0, 4000,4000,0,
                          -4000,-4000,0, 4000,4000,0, -4000,4000,0};
    float road[24] = {-1000,-1000,0, 0,-1000,0, 1000,-1000,0, 1000,0,0,
                     1000,1000,0, 0,1000,0, -1000,1000,0, -1000,0,0};
    OWPlayer player{0,0,64,0,12,1};
    OWConfig config{};
    Fixture() {
        config.triangles=triangles; config.triangleCount=2; config.height=ground.data();
        config.hnx=config.hny=41; config.hox=config.hoy=-4000; config.hstep=200;
        config.road=road; config.roadCount=8; config.townFrom=0; config.townTo=7;
        config.waterLevel=-10000; config.merchantX=-1000; config.merchantY=-1000;
        config.campX=config.campY=2000; config.humans=1; config.seed=7; config.bossX=200;
    }
    OWWorld *make() { auto *w=ow_create(&config); assert(w); return w; }
};

int main() {
    Fixture f;
    auto *legacy=f.make();
    for(int i=0;i<600;i++) ow_step(legacy,&f.player);
    OWStats original{}; ow_stats(legacy,&original); assert(original.swings>0);
    std::printf("LEGACY hash=%016llx swings=%lld bolts=%lld kills=%lld boss=%.3f\n",
        (unsigned long long)original.hash,(long long)original.swings,(long long)original.bolts,(long long)original.kills,original.bossHealth);
    ow_destroy(legacy);
#ifndef OW_MANUAL_BASELINE_ONLY
    auto *idle=f.make(); OWInput input{};
    for(int i=0;i<600;i++) assert(ow_step_input(idle,&f.player,&input)==0);
    OWStats st{};ow_stats(idle,&st);
    assert(st.ticks==600 && st.swings==0 && st.bolts==0 && st.igni==0 && st.aard==0);
    assert(st.bossHealth==4000);
    ow_destroy(idle);

    auto *manual=f.make();
    // A new session starts with its existing half-second attack cooldown.
    for(int i=0;i<60;i++) assert(ow_step_input(manual,&f.player,&input)==0);
    f.player.yawDeg=180; input.actions=OW_INPUT_MELEE;
    assert(ow_step_input(manual,&f.player,&input)==0);ow_stats(manual,&st);
    assert(st.swings==1 && st.bossHealth==4000);  // attack away from the boss never auto-aims
    input.actions=0;
    for(int i=0;i<60;i++) assert(ow_step_input(manual,&f.player,&input)==0);
    f.player.yawDeg=0;input.actions=OW_INPUT_MELEE;
    assert(ow_step_input(manual,&f.player,&input)==0);ow_stats(manual,&st);
    assert(st.swings==2 && st.bossHealth==3955);
    for(int i=0;i<20;i++) assert(ow_step_input(manual,&f.player,&input)==0);
    ow_stats(manual,&st);assert(st.swings==2); // held button obeys the cooldown

    input.actions=OW_INPUT_BOLT;input.pitchUpDeg=std::atan2(96.f,200.f)*180.f/3.14159265358979f;
    for(int i=0;i<100;i++) assert(ow_step_input(manual,&f.player,&input)==0);
    ow_stats(manual,&st);assert(st.bolts>=1 && st.bossHealth<3955);
    OWEvent events[512]{};int64_t seq=0;int n=ow_events(manual,events,512,&seq);assert(n>0);
    bool bolt=false;for(int i=0;i<n;i++) bolt|=events[i].type==OW_BOLT;assert(bolt);

    auto before=st;input.actions=0x80000000u;
    assert(ow_step_input(manual,&f.player,&input)==-1);
    input.actions=0;input.pitchUpDeg=std::numeric_limits<float>::quiet_NaN();
    assert(ow_step_input(manual,&f.player,&input)==-1);
    input.pitchUpDeg=0;f.player.eyeX=std::numeric_limits<float>::infinity();
    assert(ow_step_input(manual,&f.player,&input)==-1);f.player.eyeX=0;
    assert(ow_step_input(manual,nullptr,&input)==-1);
    assert(ow_step_input(manual,&f.player,nullptr)==-1);
    assert(ow_step_input(nullptr,&f.player,&input)==-1);
    ow_stats(manual,&st);assert(st.ticks==before.ticks && st.hash==before.hash && st.bossHealth==before.bossHealth);
    ow_destroy(manual);

    // Every manual attack respects the world's actual triangle collision.
    float wall[36]={-4000,-4000,0, 4000,-4000,0, 4000,4000,0,
                    -4000,-4000,0, 4000,4000,0, -4000,4000,0,
                    100,-1000,0, 100,1000,0, 100,1000,1000,
                    100,-1000,0, 100,1000,1000, 100,-1000,1000};
    f.config.triangles=wall;f.config.triangleCount=4;
    auto *blocked=f.make();f.config.triangles=f.triangles;f.config.triangleCount=2;
    input={OW_INPUT_MELEE|OW_INPUT_BOLT|OW_INPUT_PUSH|OW_INPUT_BURN,25};
    for(int i=0;i<300;i++) assert(ow_step_input(blocked,&f.player,&input)==0);
    ow_stats(blocked,&st);
    assert(st.swings>0 && st.bolts>0 && st.aard>0 && st.igni>0 && st.bossHealth==4000);
    ow_destroy(blocked);

    auto *reject=f.make();OWStats pristine{};ow_stats(reject,&pristine);
    input={0,0};
    f.player.onFoot=3;assert(ow_step_input(reject,&f.player,&input)==-1);f.player.onFoot=1;
    f.player.dayHours=24;assert(ow_step_input(reject,&f.player,&input)==-1);f.player.dayHours=12;
    f.player.yawDeg=std::numeric_limits<float>::quiet_NaN();assert(ow_step_input(reject,&f.player,&input)==-1);f.player.yawDeg=0;
    input.pitchUpDeg=90;assert(ow_step_input(reject,&f.player,&input)==-1);input.pitchUpDeg=0;
    f.player.eyeX=10000001;assert(ow_step_input(reject,&f.player,&input)==-1);f.player.eyeX=0;
    ow_stats(reject,&st);assert(st.ticks==0 && st.hash==pristine.hash && st.bossHealth==pristine.bossHealth);
    ow_destroy(reject);

    auto *a=f.make(),*b=f.make();
    for(int i=0;i<1200;i++) {
        f.player.yawDeg=float(i%360);input.pitchUpDeg=float(i%80)-40;
        input.actions=i%120<30 ? OW_INPUT_BOLT : i%120<60 ? OW_INPUT_MELEE : i%120<90 ? OW_INPUT_PUSH : OW_INPUT_BURN;
        assert(ow_step_input(a,&f.player,&input)==0 && ow_step_input(b,&f.player,&input)==0);
    }
    OWStats sa{},sb{};ow_stats(a,&sa);ow_stats(b,&sb);
    assert(sa.hash==sb.hash && sa.ticks==sb.ticks && sa.swings==sb.swings && sa.aard>0 && sa.igni>0);
    ow_destroy(a);ow_destroy(b);
    std::puts("MANUAL_INPUT_CONTRACT_PASS");
#endif
}
