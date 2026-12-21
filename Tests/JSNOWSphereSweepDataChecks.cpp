// Index/full-scan/C agreement on retained authored collision data. This is a
// query implementation check, not an independent oracle for RAGE game physics.
#include "collision_world.h"
#include "collision_world_c.h"
#include <array>
#include <cmath>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iterator>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
using namespace jsnowcollision;
static std::vector<char> read(const char *p){std::ifstream f(p,std::ios::binary);
    if(!f)throw std::runtime_error("input unavailable");
    return {std::istreambuf_iterator<char>(f),std::istreambuf_iterator<char>()};}
int main(int argc,char **argv){
    if(argc!=3)return 2;
    try{
        const auto payload=read(argv[1]),requests=read(argv[2]);
        if(requests.empty()||requests.size()%48)throw std::runtime_error("query extent");
        World w;std::string e;if(!w.load(payload.data(),payload.size(),e))throw std::runtime_error(e);
        char ce[128]{};
        std::unique_ptr<JSCWorld,decltype(&jsc_world_destroy)> c(
            jsc_world_create(payload.data(),payload.size(),ce,sizeof(ce)),jsc_world_destroy);
        if(!c)throw std::runtime_error(ce);
        uint64_t hits=0,tests=0,nodeVisits=0;
        const size_t count=requests.size()/48;
        for(size_t i=0;i<count;++i){
            std::array<double,6> q{};std::memcpy(q.data(),requests.data()+48*i,48);
            const double radius=.125+double(i%5)*.125;
            const Vec3 from{q[0],q[1],q[2]},to{q[3],q[4],q[5]};
            Hit a,b;std::string ea,eb;JSCHit ch{};
            const bool oa=w.sweepSphere(from,to,radius,a,ea),
                       ob=w.sweepSphere(from,to,radius,b,eb,QueryMode::FullScan);
            const int oc=jsc_world_sphere_sweep(c.get(),q.data(),q.data()+3,radius,&ch,ce,sizeof(ce));
            if(oa!=ob||oa!=bool(oc)||ea!=eb||ea!=ce)throw std::runtime_error("success/error mismatch");
            if(!oa)throw std::runtime_error("valid retained query rejected: "+ea);
            if(a.hit!=b.hit||a.fraction!=b.fraction||a.shape!=b.shape||a.kind!=b.kind||
                a.sourceNode!=b.sourceNode||a.sourcePolygon!=b.sourcePolygon||
                a.normal.x!=b.normal.x||a.normal.y!=b.normal.y||a.normal.z!=b.normal.z)
                throw std::runtime_error("index/full result mismatch");
            if(a.hit!=bool(ch.hit)||a.fraction!=ch.fraction||a.shape!=ch.shape||a.kind!=ch.kind||
               a.sourceNode!=ch.source_node||a.sourcePolygon!=ch.source_polygon||
               a.normal.x!=ch.normal_x||a.normal.y!=ch.normal_y||a.normal.z!=ch.normal_z||
               a.primitiveTests!=ch.primitive_tests||a.nodeVisits!=ch.node_visits||ch.reserved)
                throw std::runtime_error("C bridge result mismatch");
            if(a.hit){const double n=a.normal.x*a.normal.x+a.normal.y*a.normal.y+a.normal.z*a.normal.z;
                if(!std::isfinite(a.fraction)||a.fraction<0||a.fraction>1||std::abs(n-1)>1e-8)
                    throw std::runtime_error("invalid contact");}
            hits+=a.hit;tests+=a.primitiveTests;nodeVisits+=a.nodeVisits;
        }
        std::cout<<"{\"status\":\"SPHERE_SWEEP_INDEX_FULL_C_AGREE\",\"queries\":"<<count
            <<",\"hits\":"<<hits
            <<",\"indexedNarrowPhaseTests\":"<<tests<<",\"nodeVisits\":"<<nodeVisits
            <<",\"shapes\":"<<w.shapeCount()<<",\"gameplayQualified\":false}\n";
    }catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}
}
