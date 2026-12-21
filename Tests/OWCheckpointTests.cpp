// Shared-world continuity and rejection tests. This fixture contains no GTA data.
#include "pg_sim.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
#include <fstream>
struct Fixture {
    std::vector<float> ground=std::vector<float>(41*41,0);
    float tri[18]={-4000,-4000,0,4000,-4000,0,4000,4000,0,-4000,-4000,0,4000,4000,0,-4000,4000,0};
    float road[24]={-1000,-1000,0,0,-1000,0,1000,-1000,0,1000,0,0,1000,1000,0,0,1000,0,-1000,1000,0,-1000,0,0};
    OWConfig c{};
    Fixture() {
        c.triangles=tri;c.triangleCount=2;c.height=ground.data();c.hnx=c.hny=41;c.hox=c.hoy=-4000;c.hstep=200;
        c.road=road;c.roadCount=8;c.townFrom=0;c.townTo=7;c.waterLevel=-10000;c.merchantX=c.merchantY=-1000;
        c.campX=c.campY=2000;c.humans=48;c.animals=16;c.carts=4;c.props=12;c.seed=7;c.bossX=200;
    }
    OWWorld *make() { auto *w=ow_create(&c);assert(w);return w; }
};
std::vector<uint8_t> save(OWWorld *w) {
    int n=ow_checkpoint_size(w);if(n<0)std::fprintf(stderr,"SAVE: %s\n",pg_error());assert(n>0);
    std::vector<uint8_t> b(n);assert(ow_checkpoint_write(w,b.data(),n)==n);return b;
}
void put(std::vector<uint8_t> &b,size_t p,uint64_t v,int n=4) { for(int k=0;k<n;k++)b.at(p+k)=uint8_t(v>>(8*k)); }
void seal(std::vector<uint8_t> &b) { uint64_t h=14695981039346656037ull;for(size_t i=0;i<b.size()-8;i++){h^=b[i];h*=1099511628211ull;}put(b,b.size()-8,h,8); }
void reject(OWWorld *w,const std::vector<uint8_t> &b) {
    auto before=save(w);assert(ow_checkpoint_restore(w,b.data(),int(b.size()))==-1);assert(*pg_error());assert(save(w)==before);
}
void step(OWWorld *w,int k) {
    OWPlayer p{float(k%300)-150,float((k/300)%3)*200,64,float(k%360),float(k%24),1};
    OWInput in{uint32_t((k/80)%16),float((k%60)-30)}; assert(ow_step_input(w,&p,&in)==0);
}
void equalDraws(OWWorld *a,OWWorld *b) {
    PGDraw da[4096]{},db[4096]{};int na=ow_draws(a,da,4096),nb=ow_draws(b,db,4096);
    assert(na==nb && std::memcmp(da,db,size_t(na)*sizeof(PGDraw))==0);
    OWEvent ea[512]{},eb[512]{};int64_t sa=0,sb=0;na=ow_events(a,ea,512,&sa);nb=ow_events(b,eb,512,&sb);
    assert(na==nb && sa==sb && std::memcmp(ea,eb,size_t(na)*sizeof(OWEvent))==0);
}
int main(int argc,char **argv) {
    Fixture f;auto *a=f.make(),*b=f.make();auto initial=save(a);
    assert(ow_checkpoint_restore(b,initial.data(),int(initial.size()))==0);assert(save(b)==initial);
    for(int i=0;i<900;i++)step(a,i);
    auto bytes=save(a);assert(bytes!=initial);
    // Actual file round trip, then restore into an independently created world.
    if(argc>1) { std::ofstream out(argv[1],std::ios::binary);out.write(reinterpret_cast<const char *>(bytes.data()),bytes.size());out.close();
        std::ifstream in(argv[1],std::ios::binary);std::vector<uint8_t> disk((std::istreambuf_iterator<char>(in)),{});assert(disk==bytes);bytes=std::move(disk); }
    assert(ow_checkpoint_restore(b,bytes.data(),int(bytes.size()))==0);assert(save(b)==bytes);equalDraws(a,b);
    OWStats st{};ow_stats(b,&st);assert(st.ticks==900 && st.lastStepMs==0 && st.meanStepMs==0);
    auto consumed=ow_event_sequence(b);OWEvent events[512]{};assert(ow_events(b,events,512,&consumed)==0);
    for(int k=900;k<2100;k++){step(a,k);step(b,k);if(k%60==0){assert(save(a)==save(b));equalDraws(a,b);}}
    assert(save(a)==save(b));ow_stats(a,&st);assert(st.swings>0 && st.bolts>0 && st.aard>0 && st.igni>0);
    // Every rejected payload leaves the full live state byte-for-byte untouched.
    auto broken=bytes;broken[170]^=1;reject(b,broken);
    for(size_t n=0;n<bytes.size();n+=97)reject(b,std::vector<uint8_t>(bytes.begin(),bytes.begin()+n));
    broken=bytes;broken.push_back(0);seal(broken);reject(b,broken);
    for(auto pair:std::vector<std::pair<size_t,uint32_t>>{{0,0},{4,999},{120,0x7fc00000},{140,9},{201,0xffffffff},{205+60,0x7f800000}}) {
        broken=bytes;put(broken,pair.first,pair.second);seal(broken);reject(b,broken);
    }
    broken=bytes;put(broken,16,0,8);seal(broken);reject(b,broken); // invalid random state
    // Hand-counted OWS1 field positions: fixed state is201 bytes, human
    // count4, each human145; these hostile indices must never reach stepping.
    broken=bytes;put(broken,205+116,0);put(broken,205+120,48);seal(broken);reject(b,broken);
    broken=bytes;put(broken,205+48*145+4+84,16);seal(broken);reject(b,broken); // animal leader
    broken=bytes;put(broken,205+48*145+4+100,48);seal(broken);reject(b,broken); // animal prey
    broken=bytes;broken.at(205+140)=2;seal(broken);reject(b,broken); // noncanonical bool
    // Exact source/configuration binding, not a matching title string.
    f.ground[2]=1;auto *other=f.make();reject(other,bytes);ow_destroy(other);f.ground[2]=0;
    f.c.seed++;other=f.make();reject(other,bytes);ow_destroy(other);f.c.seed--;
    f.road[2]=1;other=f.make();reject(other,bytes);ow_destroy(other);f.road[2]=0;
    f.c.humans++;other=f.make();reject(other,bytes);ow_destroy(other);
    std::vector<uint8_t> guard(8,0xa5);assert(ow_checkpoint_write(a,guard.data(),8)==-1);assert(guard==std::vector<uint8_t>(8,0xa5));
    assert(ow_checkpoint_write(a,nullptr,0)==-1);assert(ow_checkpoint_size(nullptr)==-1);
    assert(ow_checkpoint_restore(b,nullptr,8)==-1);assert(ow_checkpoint_restore(b,bytes.data(),-1)==-1);
    assert(ow_checkpoint_restore(b,bytes.data(),2*1024*1024+1)==-1);assert(ow_checkpoint_restore(nullptr,bytes.data(),int(bytes.size()))==-1);
    std::printf("CHECKPOINT_PASS bytes=%zu resumed_steps=1200 full_state_draw_events_equal=yes rejection_atomic=yes\n",bytes.size());
    ow_destroy(a);ow_destroy(b);
    // Save during every phase of a boss attack, including its fire effect.
    Fixture flame;flame.c.bossX=1000;auto *fire=flame.make();bool sawFire=false;
    OWPlayer p{0,0,64,0,12,1};OWInput idle{};
    for(int k=0;k<360;k++) {
        assert(ow_step_input(fire,&p,&idle)==0);
        PGDraw draws[4096]{};int n=ow_draws(fire,draws,4096);
        for(int i=0;i<n;i++)sawFire|=draws[i].kind==PG_FIRE && draws[i].variant==3;
        auto snapshot=save(fire);assert(ow_checkpoint_restore(fire,snapshot.data(),int(snapshot.size()))==0);
    }
    assert(sawFire);ow_destroy(fire);std::puts("CHECKPOINT_ACTIVE_FIRE_PASS");
}
