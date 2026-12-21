// Exercise the actual app's shared-world C API using an unpacked diagnostic
// package. This validates construction and control plumbing, not title logic.
#include "pg_sim.h"
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <vector>

static std::vector<uint8_t> read(const char *path) {
    std::ifstream f(path, std::ios::binary);
    if (!f) throw std::runtime_error("cannot read test input");
    return {std::istreambuf_iterator<char>(f), {}};
}
template<class T> static T scalar(const std::vector<uint8_t>& b, size_t off) {
    if (off + sizeof(T) > b.size()) throw std::runtime_error("truncated input");
    T out; std::memcpy(&out, b.data() + off, sizeof(T)); return out;
}
static std::vector<float> floats(const std::vector<uint8_t>& b, size_t off, size_t n) {
    if (off > b.size() || n > (b.size() - off) / sizeof(float)) throw std::runtime_error("truncated float array");
    std::vector<float> out(n); std::memcpy(out.data(), b.data() + off, n * sizeof(float)); return out;
}
int main(int argc, char **argv) {
    if (argc != 3) { std::cerr << "usage: OWPackSmoke openworld.rules mesh-float32.bin\n"; return 2; }
    auto r = read(argv[1]), m = read(argv[2]);
    if (r.size() < 92 || std::memcmp(r.data(), "OWR1", 4) != 0 || m.size() % 36)
        throw std::runtime_error("invalid input headers");
    int32_t n[8]; float f[14]; std::memcpy(n,r.data()+4,sizeof n); std::memcpy(f,r.data()+36,sizeof f);
    if (n[0] != 0 || n[1] < 2 || n[2] < 2 || n[3] < 0 || n[4] < 0 || n[5] < 8)
        throw std::runtime_error("unexpected rules dimensions");
    auto triangles = floats(m,0,m.size()/4);
    size_t at=92, heights=size_t(n[1])*size_t(n[2]);
    auto h=floats(r,at,heights);at+=heights*4;
    auto obstacles=floats(r,at,size_t(n[3])*3);at+=size_t(n[3])*3*4;
    auto boxes=floats(r,at,size_t(n[4])*6);at+=size_t(n[4])*6*4;
    auto road=floats(r,at,size_t(n[5])*3);
    OWConfig c{};c.triangles=triangles.data();c.triangleCount=int32_t(m.size()/36);
    c.height=h.data();c.hnx=n[1];c.hny=n[2];c.hox=f[0];c.hoy=f[1];c.hstep=f[2];
    c.obstacles=obstacles.data();c.obstacleCount=n[3];c.boxes=boxes.data();c.boxCount=n[4];
    c.road=road.data();c.roadCount=n[5];c.townFrom=n[6];c.townTo=n[7];
    c.waterLevel=f[3];c.swampX=f[4];c.swampY=f[5];c.swampR=f[6];c.campX=f[7];c.campY=f[8];
    c.merchantX=f[9];c.merchantY=f[10];c.merchantYaw=f[11];c.spawnX=f[12];c.spawnY=f[13];
    // Isolate player actions: the full population's NPC attacks share the
    // aggregate counters, so they cannot establish whether the player acted.
    c.seed=7;c.humans=1;c.animals=0;c.carts=0;c.props=0;
    OWWorld *w=ow_create(&c); if (!w) { std::cerr << pg_error() << '\n'; return 1; }
    OWPlayer player{f[12],f[13],h[h.size()/2]+64,0,12,1}; OWInput idle{};
    for (int i=0;i<60;i++) assert(ow_step_input(w,&player,&idle)==0);
    OWStats s{};ow_stats(w,&s);assert(s.ticks==60 && s.swings==0 && s.bolts==0 && s.aard==0 && s.igni==0);
    OWInput attack{OW_INPUT_MELEE,0};assert(ow_step_input(w,&player,&attack)==0);ow_stats(w,&s);
    assert(s.ticks==61 && s.swings==1);
    std::cout << "STATIC_AREA_SHARED_WORLD_OK triangles=" << c.triangleCount << " road=" << c.roadCount
              << " ticks=" << s.ticks << " swings=" << s.swings << '\n';
    ow_destroy(w);
    c.humans=160;c.animals=48;c.carts=6;c.props=36;
    w=ow_create(&c);if (!w) { std::cerr << pg_error() << '\n';return 1; }
    for (int i=0;i<60;i++) assert(ow_step_input(w,&player,&idle)==0);
    ow_stats(w,&s);assert(s.ticks==60);
    std::cout << "STATIC_AREA_FULL_POPULATION_OK ticks=" << s.ticks << " active=" << s.active << '\n';
    ow_destroy(w);
}
