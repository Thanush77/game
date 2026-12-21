// Continuous collision dependency: literal geometric answers, not GTA physics.
#include "collision_world.h"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <string>
#include <vector>
using namespace jsnowcollision;
static unsigned checks=0;
static void check(bool yes,const char *why){++checks;if(!yes){std::cerr<<why<<'\n';std::exit(1);}}
static void u32(std::vector<uint8_t>&b,uint32_t x){for(unsigned i=0;i<4;++i)b.push_back(uint8_t(x>>(8*i)));}
static void f32(std::vector<uint8_t>&b,float x){uint32_t q;std::memcpy(&q,&x,4);u32(b,q);}
struct Primitive {uint32_t kind;std::vector<float> p;float radius=0;};
// One leaf, deliberately broad bounds; tests must not mistake the BVH box for
// actual geometry. Large box bounds also exercise cancellation on short paths.
static std::vector<uint8_t> payload(const std::vector<Primitive>&s){
    std::vector<uint8_t>b={'J','S','C','L','0','0','0','1'};
    u32(b,uint32_t(s.size()));u32(b,1);u32(b,0);u32(b,0);
    unsigned id=0;
    for(auto shape:s){u32(b,shape.kind);u32(b,id++);u32(b,7);u32(b,23);
        shape.p.resize(12,0);for(float x:shape.p)f32(b,x);
        f32(b,shape.radius);f32(b,.125f);u32(b,0);u32(b,0);}
    for(float x:{-2e6f,-2e6f,-2e6f,2e6f,2e6f,2e6f})f32(b,x);
    u32(b,1);u32(b,0);u32(b,uint32_t(s.size()));u32(b,0);return b;
}
static void load(World&w,const std::vector<Primitive>&s){auto b=payload(s);std::string e;
    check(w.load(b.data(),b.size(),e),"fixture load rejected");}
static Hit sweep(World&w,Vec3 a,Vec3 b,double r,bool expected,double t=1){
    std::string e;Hit h,full;
    check(w.sweepSphere(a,b,r,h,e),"valid sweep rejected");
    check(e.empty(),"successful sweep retained error");
    check(h.hit==expected,"sweep hit/miss mismatch");
    check(w.sweepSphere(a,b,r,full,e,QueryMode::FullScan),"full sweep rejected");
    check(h.hit==full.hit&&h.fraction==full.fraction&&h.shape==full.shape&&
        h.normal.x==full.normal.x&&h.normal.y==full.normal.y&&h.normal.z==full.normal.z,
        "indexed/full sweep mismatch");
    if(expected){check(std::abs(h.fraction-t)<1e-8,"wrong sweep fraction");
        check(h.sourceNode==7&&h.sourcePolygon==23,"sweep lost source identity");
        check(std::abs(h.normal.x*h.normal.x+h.normal.y*h.normal.y+h.normal.z*h.normal.z-1)<1e-8,
              "sweep normal not unit length");}
    return h;
}
// Independent numeric oracle: minimize the convex squared distance along a
// path, then bisect its first radius crossing. The reference uses coordinate
// clamping, not the runtime's swept faces/capsules or quadratic roots.
static void distanceOracle(World&w,unsigned profile,unsigned &samples){
    uint64_t state=0x789abc012345ULL+profile;
    auto random=[&](){state=state*6364136223846793005ULL+1442695040888963407ULL;
        return double(state>>11)/double(uint64_t(1)<<53);};
    auto distance=[&](Vec3 p){
        if(profile==0){ // closed [0,1]^3 box
            const double x=p.x-std::clamp(p.x,0.,1.),y=p.y-std::clamp(p.y,0.,1.),z=p.z-std::clamp(p.z,0.,1.);
            return x*x+y*y+z*z;
        }
        if(profile==4){ // finite unit z cylinder, including rounded rim distance
            const double radial=std::max(std::sqrt(p.x*p.x+p.y*p.y)-1.,0.);
            const double axial=std::max(std::abs(p.z)-1.,0.);return radial*radial+axial*axial;
        }
        if(profile==1||profile==2){ // unit sphere or radius-one z capsule
            const double z=profile==1?p.z:p.z-std::clamp(p.z,-1.,1.);
            const double separation=std::max(0.,std::sqrt(p.x*p.x+p.y*p.y+z*z)-1.);
            return separation*separation;
        }
        // Fixed triangle (-1,-1), (1,-1), (0,1). Signed half-planes
        // independently identify projected face membership.
        if(p.y>=-1&&p.y<=1-2*std::abs(p.x))return p.z*p.z;
        double best=std::numeric_limits<double>::infinity();
        const double v[3][2]={{-1,-1},{1,-1},{0,1}};
        for(unsigned j=0;j<3;++j){const auto&a=v[j];const auto&b=v[(j+1)%3];
            const double x=b[0]-a[0],y=b[1]-a[1];
            const double t=std::clamp(((p.x-a[0])*x+(p.y-a[1])*y)/(x*x+y*y),0.,1.);
            const double dx=p.x-a[0]-t*x,dy=p.y-a[1]-t*y;
            best=std::min(best,dx*dx+dy*dy+p.z*p.z);}
        return best;
    };
    for(unsigned i=0;i<512;++i){
        const Vec3 a{random()*6-3,random()*6-3,random()*6-3},b{random()*6-3,random()*6-3,random()*6-3};
        const double r=.05+random()*.75,r2=r*r;
        auto gap=[&](double t){return distance({a.x+(b.x-a.x)*t,a.y+(b.y-a.y)*t,a.z+(b.z-a.z)*t})-r2;};
        double lo=0,hi=1;
        for(unsigned j=0;j<100;++j){const double l=(2*lo+hi)/3,u=(lo+2*hi)/3;
            if(gap(l)<gap(u))hi=u;else lo=l;}
        double minimum=(lo+hi)/2;
        if(gap(0)<gap(minimum))minimum=0;if(gap(1)<gap(minimum))minimum=1;
        if(std::abs(gap(minimum))<1e-9)continue; // ambiguity around a numerical tangent
        const bool expected=gap(minimum)<0;
        double first=0;
        if(expected&&gap(0)>0){lo=0;hi=minimum;
            for(unsigned j=0;j<100;++j){const double mid=(lo+hi)/2;if(gap(mid)>0)lo=mid;else hi=mid;}
            first=(lo+hi)/2;}
        sweep(w,a,b,r,expected,first);++samples;
    }
}
int main(){
    World w;std::string e;Hit h;
    const Primitive tri{0,{-1,-1,0,1,-1,0,0,1,0}};
    load(w,{tri});
    h=sweep(w,{0,0,2},{0,0,-2},.5,true,.375);check(h.normal.z>0,"top face normal");
    h=sweep(w,{0,0,-2},{0,0,2},.5,true,.375);check(h.normal.z<0,"bottom face normal");
    sweep(w,{0,0,2},{0,0,.5},.5,true,1); // endpoint touch
    h=sweep(w,{0,0,.25},{0,0,2},.5,true,0);check(h.normal.z>0,"initial overlap flipped outward normal");
    sweep(w,{0,0,.5},{0,0,.5},.5,true,0); // stationary contact
    sweep(w,{0,0,2},{0,0,2},.5,false);
    sweep(w,{-2,0,.51},{2,0,.51},.5,false); // broad-phase overlap, true miss
    sweep(w,{0,-3,0},{0,0,0},.5,true,.5); // coplanar travel reaches an edge
    h=sweep(w,{0,-3,.3},{0,0,.3},.5,true,1.6/3);
    check(std::abs(h.normal.y+.8)<1e-8&&std::abs(h.normal.z-.6)<1e-8,"edge contact normal");
    sweep(w,{-3,-1,0},{0,-1,0},.5,true,.5); // vertex sphere
    sweep(w,{0,0,1e6},{0,0,-1e6},.25,true,(1e6-.25)/2e6); // no thin-wall tunnelling
    load(w,{{0,{0,0,0,0,0,0,0,0,0}}}); // degenerate triangle is its vertex set
    sweep(w,{-2,0,0},{2,0,0},.5,true,.375);
    load(w,{{0,{-1,0,0,0,0,0,1,0,0}}});
    sweep(w,{0,-2,0},{0,2,0},.5,true,.375);
    load(w,{{1,{0,0,0},1}});
    sweep(w,{-3,0,0},{3,0,0},.5,true,.25);
    sweep(w,{-3,1.5,0},{3,1.5,0},.5,true,.5); // exact tangent
    sweep(w,{-3,1.500001,0},{3,1.500001,0},.5,false);
    sweep(w,{-1e12,1.500001,0},{1e12,1.500001,0},.5,false);
    sweep(w,{-1e12,1.5,0},{1e12,1.5,0},.5,true,.5);
    h=sweep(w,{1.25,0,0},{3,0,0},.5,true,0);check(h.normal.x>0,"sphere overlap normal");
    sweep(w,{0,0,0},{0,0,0},.5,true,0);
    load(w,{{1,{1e6f,0,0},1}});
    sweep(w,{1e6-2,0,0},{1e6+2,0,0},.5,true,.125);
    load(w,{{2,{0,0,-1,0,0,1},1}});
    sweep(w,{-3,0,0},{3,0,0},.5,true,.25);
    sweep(w,{0,0,4},{0,0,-4},.5,true,1.5/8); // rounded end
    sweep(w,{-3,1.5,0},{3,1.5,0},.5,true,.5);
    sweep(w,{-3,2,0},{3,2,0},.5,false);
    load(w,{{2,{0,0,0,0,0,0},1}}); // degenerate capsule = sphere
    sweep(w,{-3,0,0},{3,0,0},.5,true,.25);
    load(w,{{1,{0,0,0},0}});sweep(w,{-1,0,0},{1,0,0},1e-6,true,(1-1e-6)/2);
    const Primitive box{3,{0,0,0,1,0,0,0,1,0,0,0,1}};
    load(w,{box});
    sweep(w,{-1,.5,.5},{2,.5,.5},.5,true,1./6);
    sweep(w,{-1,1.3,.5},{2,1.3,.5},.5,true,.2); // rounded edge
    sweep(w,{-1,1.3,1.3},{2,1.3,1.3},.5,true,(1-std::sqrt(.07))/3); // rounded corner
    sweep(w,{-1,1.4,1.4},{2,1.4,1.4},.5,false); // expanded AABB would falsely hit
    sweep(w,{.5,.5,.5},{2,.5,.5},.5,true,0);
    sweep(w,{.5,.5,.5},{.5,.5,.5},.5,true,0);
    load(w,{{3,{0,0,0,0,1,0,-1,0,0,0,0,1}}});
    h=sweep(w,{1,.5,.5},{-2,.5,.5},.5,true,1./6);check(h.normal.x>0,"rotated box normal");
    load(w,{{3,{0,0,0,1,0,0,1,1,0,0,0,1}}}); // true skew, not an OBB assumption
    sweep(w,{1,.5,2},{1,.5,-1},.5,true,1./6);
    // Material margins are retained data, never implicitly inflated into a query.
    load(w,{{1,{0,0,0},1}});sweep(w,{-3,1.6,0},{3,1.6,0},.5,false);
    for(double r:{0.,-1.,double(INFINITY),double(NAN),1e13,1e-8,1e-200,std::numeric_limits<double>::denorm_min()}){
        h.hit=true;check(!w.sweepSphere({-3,0,0},{3,0,0},r,h,e),"bad radius accepted");
        check(!h.hit&&h.fraction==1&&!e.empty(),"rejected sweep left stale output");}
    check(!w.sweepSphere({NAN,0,0},{3,0,0},.5,h,e),"NaN position accepted");
    check(!w.sweepSphere({-3,0,0},{INFINITY,0,0},.5,h,e),"infinite position accepted");
    check(!w.sweepSphere({-3,0,0},{3,0,0},.5,h,e,static_cast<QueryMode>(7)),"unknown sweep mode accepted");
    World empty;check(!empty.sweepSphere({0,0,0},{1,0,0},.5,h,e),"empty sweep accepted");
    const Primitive cylinder{4,{0,0,-1,0,0,1},1};
    load(w,{cylinder});
    sweep(w,{-3,0,0},{3,0,0},.5,true,.25);
    h=sweep(w,{0,0,3},{0,0,-3},.5,true,.25);check(h.normal.z>0,"cylinder cap normal");
    sweep(w,{-3,1.5,0},{3,1.5,0},.5,true,.5); // side tangent
    sweep(w,{-3,1.500001,0},{3,1.500001,0},.5,false);
    sweep(w,{1.3,0,3},{1.3,0,-3},.5,true,1.6/6); // rounded rim, not capsule cap
    sweep(w,{-3,0,1.3},{3,0,1.3},.5,true,1.6/6);
    sweep(w,{-3,0,1.6},{3,0,1.6},.5,false);
    sweep(w,{0,0,0},{3,0,0},.5,true,0);
    sweep(w,{0,0,0},{0,0,0},.5,true,0);
    sweep(w,{1.3,0,1.3},{1.3,0,1.3},.5,true,0);
    sweep(w,{-3,5,0},{3,5,0},.5,false);
    load(w,{{4,{-1,0,0,1,0,0},1}});
    h=sweep(w,{3,0,0},{-3,0,0},.5,true,.25);check(h.normal.x>0,"rotated cylinder cap normal");
    load(w,{{4,{0,0,-1,0,0,1},0}}); // zero-radius cylinder becomes a segment
    sweep(w,{-3,0,0},{3,0,0},.5,true,2.5/6);
    // Nearest primitive and deterministic identity for coincident surfaces.
    load(w,{tri,{0,{-1,-1,1,1,-1,1,0,1,1}},tri});
    h=sweep(w,{0,0,3},{0,0,-3},.5,true,.25);check(h.shape==1,"sweep not nearest");
    load(w,{tri,tri});h=sweep(w,{0,0,2},{0,0,-2},.5,true,.375);check(h.shape==0,"unstable sweep tie");
    unsigned samples=0;
    load(w,{box});distanceOracle(w,0,samples);
    load(w,{{1,{0,0,0},1}});distanceOracle(w,1,samples);
    load(w,{{2,{0,0,-1,0,0,1},1}});distanceOracle(w,2,samples);
    load(w,{tri});distanceOracle(w,3,samples);
    load(w,{cylinder});distanceOracle(w,4,samples);
    std::cout<<"sphere sweep analytic checks="<<checks<<" independent-distance-paths="<<samples<<" PASS\n";
}
