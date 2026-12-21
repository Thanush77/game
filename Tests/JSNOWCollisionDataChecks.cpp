// Compare the prepared original-data index with a full scan of the same solids.
// This verifies the acceleration/loader boundary, not RAGE physical response.
#include "collision_world.h"
#include "collision_world_c.h"
#include <array>
#include <chrono>
#include <cmath>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iterator>
#include <memory>
#include <string>
#include <vector>
using namespace jsnowcollision;
static std::vector<char> read(const char *path) {
    std::ifstream f(path,std::ios::binary);
    if(!f)throw std::runtime_error("input file unavailable");
    return {std::istreambuf_iterator<char>(f),std::istreambuf_iterator<char>()};
}
int main(int argc,char **argv) {
    if(argc!=3){std::cerr<<"usage: collision-data-checks PAYLOAD QUERIES\n";return 2;}
    try {
        const auto payload=read(argv[1]),requests=read(argv[2]);
        if(requests.empty()||requests.size()%(6*sizeof(double)))throw std::runtime_error("query extent");
        World world;std::string error;
        if(!world.load(payload.data(),payload.size(),error))throw std::runtime_error(error);
        char bridgeError[128]{};
        std::unique_ptr<JSCWorld,decltype(&jsc_world_destroy)> bridge(
            jsc_world_create(payload.data(),payload.size(),bridgeError,sizeof(bridgeError)),jsc_world_destroy);
        if(!bridge||jsc_world_shapes(bridge.get())!=world.shapeCount())
            throw std::runtime_error(std::string("C bridge load: ")+bridgeError);
        uint64_t hits=0,indexedTests=0,fullTests=0,nodeVisits=0;
        const auto started=std::chrono::steady_clock::now();
        const size_t count=requests.size()/(6*sizeof(double));
        for(size_t i=0;i<count;++i){
            // Test input is little-endian IEEE754 double, authored by the runner.
            std::array<double,6> q{};std::memcpy(q.data(),requests.data()+i*sizeof(q),sizeof(q));
            Vec3 from{q[0],q[1],q[2]},to{q[3],q[4],q[5]};Hit a,b;
            if(!world.cast(from,to,a,error)||!world.cast(from,to,b,error,QueryMode::FullScan))
                throw std::runtime_error(error);
            if(a.hit!=b.hit||(a.hit&&(a.fraction!=b.fraction||a.shape!=b.shape||
                a.sourceNode!=b.sourceNode||a.sourcePolygon!=b.sourcePolygon||
                a.normal.x!=b.normal.x||a.normal.y!=b.normal.y||a.normal.z!=b.normal.z)))
                throw std::runtime_error("index/full-scan mismatch at query "+std::to_string(i));
            JSCHit c{};
            if(!jsc_world_segment(bridge.get(),q.data(),q.data()+3,&c,bridgeError,sizeof(bridgeError)))
                throw std::runtime_error(std::string("C bridge query: ")+bridgeError);
            if(bool(c.hit)!=a.hit||c.fraction!=a.fraction||c.shape!=a.shape||
                c.kind!=a.kind||c.source_node!=a.sourceNode||c.source_polygon!=a.sourcePolygon||
                c.normal_x!=a.normal.x||c.normal_y!=a.normal.y||c.normal_z!=a.normal.z||
                c.primitive_tests!=a.primitiveTests||c.node_visits!=a.nodeVisits||c.reserved)
                throw std::runtime_error("C bridge mismatch at query "+std::to_string(i));
            hits+=a.hit;indexedTests+=a.primitiveTests;fullTests+=b.primitiveTests;nodeVisits+=a.nodeVisits;
        }
        const double elapsed=std::chrono::duration<double>(std::chrono::steady_clock::now()-started).count();
        std::cout<<"{\"status\":\"INDEX_AND_C_BRIDGE_MATCH_FULL_SCAN\",\"shapes\":"<<world.shapeCount()
            <<",\"nodes\":"<<world.nodeCount()<<",\"queries\":"<<count<<",\"hits\":"<<hits
            <<",\"indexedPrimitiveTests\":"<<indexedTests<<",\"fullScanPrimitiveTests\":"<<fullTests
            <<",\"nodeVisits\":"<<nodeVisits<<",\"comparisonSeconds\":"<<elapsed
            <<",\"gameplayQualified\":false}\n";
    }catch(const std::exception&e){std::cerr<<e.what()<<"\n";return 1;}
}
