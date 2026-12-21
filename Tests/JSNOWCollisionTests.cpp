// Literal geometry oracles plus adversarial prepared-payload checks.
#include "collision_world.h"
#include <cmath>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>
#include <cstdlib>
using namespace jsnowcollision;
static int checks=0;
static void check(bool yes,const char *what) { ++checks; if(!yes){std::cerr<<what<<"\n";std::exit(1);} }
static void u32(std::vector<uint8_t>&b,uint32_t x){for(int i=0;i<4;++i)b.push_back(uint8_t(x>>(i*8)));}
static void f32(std::vector<uint8_t>&b,float x){uint32_t q;std::memcpy(&q,&x,4);u32(b,q);}
static void patch(std::vector<uint8_t>&b,size_t at,uint32_t x){for(int i=0;i<4;++i)b.at(at+i)=uint8_t(x>>(i*8));}
static uint32_t bits(float x){uint32_t q;std::memcpy(&q,&x,4);return q;}
static std::vector<uint8_t> one(uint32_t kind,std::vector<float> points,float radius=0) {
    std::vector<uint8_t>b={'J','S','C','L','0','0','0','1'};
    u32(b,1);u32(b,1);u32(b,0);u32(b,0);
    u32(b,kind);u32(b,0);u32(b,7);u32(b,23);
    points.resize(12,0);for(float x:points)f32(b,x);
    f32(b,radius);f32(b,0.04f);f32(b,0);f32(b,0);
    for(float x:{-20.f,-20.f,-20.f,20.f,20.f,20.f})f32(b,x);
    u32(b,1);u32(b,0);u32(b,1);u32(b,0);
    return b;
}
static Hit cast(World&w,Vec3 a,Vec3 b,bool hit,double t) {
    Hit h;std::string error;check(w.cast(a,b,h,error),"valid segment rejected");
    check(h.hit==hit,"wrong hit/miss");
    if(hit){check(std::abs(h.fraction-t)<1e-8,"wrong contact fraction");
        check(h.sourceNode==7&&h.sourcePolygon==23,"source identity changed");
        const double n=h.normal.x*h.normal.x+h.normal.y*h.normal.y+h.normal.z*h.normal.z;
        check(std::abs(n-1)<1e-8,"nonunit normal");}
    return h;
}
int main(){
    std::string error;World w;
    auto tri=one(0,{-1,-1,0, 1,-1,0, 0,1,0});
    check(w.load(tri.data(),tri.size(),error),"triangle load");
    auto h=cast(w,{0,0,2},{0,0,-2},true,.5);check(h.normal.z>0,"floor normal");
    cast(w,{0,0,-2},{0,0,2},true,.5);cast(w,{2,0,2},{2,0,-2},false,0);
    cast(w,{0,0,0},{0,0,1},true,0);cast(w,{0,0,2},{0,0,0},true,1);
    cast(w,{-2,0,0},{2,0,0},false,0); // coplanar triangle has no isolated surface crossing
    auto sphere=one(1,{0,0,0},1);
    check(w.load(sphere.data(),sphere.size(),error),"sphere load");
    cast(w,{-2,0,0},{2,0,0},true,.25);cast(w,{0,0,0},{3,0,0},true,0);
    cast(w,{-2,1,0},{2,1,0},true,.5);cast(w,{-2,1.1,0},{2,1.1,0},false,0);
    for(uint32_t kind:{2u,4u}){
        auto b=one(kind,{0,0,-1,0,0,1},1);check(w.load(b.data(),b.size(),error),"axial primitive load");
        cast(w,{-2,0,0},{2,0,0},true,.25);cast(w,{0,0,0},{3,0,0},true,0);
        cast(w,{-2,2,0},{2,2,0},false,0);
        cast(w,{0,0,3},{0,0,-3},true,kind==2?1./6:1./3);
        cast(w,{-2,1,0},{2,1,0},true,.5);
        cast(w,{0,0,3},{0,0,2.5},false,0);
    }
    auto box=one(3,{0,0,0, 1,0,0, 0,2,0, 0,0,3});
    check(w.load(box.data(),box.size(),error),"box load");
    cast(w,{-1,1,1},{3,1,1},true,.25);cast(w,{.5,1,1},{3,1,1},true,0);
    cast(w,{-1,3,1},{3,3,1},false,0);cast(w,{.5,1,5},{.5,1,1},true,.5);
    auto rotated=one(3,{0,0,0, 0,1,0, -2,0,0, 0,0,3});
    check(w.load(rotated.data(),rotated.size(),error),"rotated box load");
    cast(w,{1,.5,1},{-3,.5,1},true,.25);
    auto mutations=std::vector<std::pair<size_t,uint32_t>>{
        {8,1000001},{12,0},{16,1},{20,1},{24,7},{28,1},{32,4096},
        {40,bits(NAN)},{88,bits(-1)},{100,1}, // radius and reserved shape float
        {104,bits(10)},{128,100},{132,1},{136,9},{140,1}
    };
    for(auto m:mutations){auto bad=tri;patch(bad,m.first,m.second);
        check(!w.load(bad.data(),bad.size(),error),"corrupt package accepted");
        // Transactional replacement: valid previous world must survive.
        cast(w,{1,.5,1},{-3,.5,1},true,.25);}
    for(size_t n:{size_t(0),size_t(8),tri.size()-1})check(!w.load(tri.data(),n,error),"truncated accepted");
    auto trailing=tri;trailing.push_back(0);check(!w.load(trailing.data(),trailing.size(),error),"trailing accepted");
    Hit q;check(!w.cast({0,0,0},{0,0,0},q,error),"zero segment accepted");
    check(!w.cast({NAN,0,0},{1,1,1},q,error),"NaN query accepted");
    check(!q.hit,"bad query retained old hit");
    World empty;check(!empty.cast({0,0,1},{0,0,-1},q,error),"empty world accepted");
    // Nine separate planes force two leaves. Hand-built topology catches a
    // loader that accepts gaps/overlaps or a query that stops at the first hit.
    std::vector<uint8_t> many={'J','S','C','L','0','0','0','1'};
    u32(many,9);u32(many,3);u32(many,0);u32(many,0);
    for(int i=0;i<9;++i){auto s=one(0,{-1,-1,float(i),1,-1,float(i),0,1,float(i)});
        patch(s,28,uint32_t(i));many.insert(many.end(),s.begin()+24,s.begin()+104);}
    auto node=[&](float lo,float hi,uint32_t end,uint32_t first,uint32_t count){
        for(float x:{-1.f,-1.f,lo,1.f,1.f,hi})f32(many,x);
        u32(many,end);u32(many,first);u32(many,count);u32(many,0);};
    node(0,8,3,0,0);node(0,3,2,0,4);node(4,8,3,4,5);
    check(w.load(many.data(),many.size(),error),"multi-leaf load");
    h=cast(w,{0,0,10},{0,0,-10},true,.1);check(h.shape==8,"not nearest plane");
    Hit full;check(w.cast({0,0,10},{0,0,-10},full,error,QueryMode::FullScan),"full scan");
    check(full.shape==h.shape&&full.fraction==h.fraction,"index/full scan differ");
    check(full.primitiveTests==9,"full scan skipped primitives");
    const size_t nodes=24+9*80;
    for(auto m:std::vector<std::pair<size_t,uint32_t>>{{nodes+24,2},{nodes+40+28,1},
            {nodes+40+32,5},{nodes+40+24,3},{nodes+80+8,bits(5)}}){
        auto bad=many;patch(bad,m.first,m.second);check(!w.load(bad.data(),bad.size(),error),"bad tree accepted");}
    std::cout<<"collision native checks="<<checks<<" PASS\n";
}
