// SPDX-License-Identifier: GPL-3.0-or-later
#include "collision_world_c.h"
#include "collision_world.h"
#include <algorithm>
#include <cstring>
#include <memory>
#include <string>

struct JSCWorld { jsnowcollision::World value; };
namespace {
void report(char *buffer,size_t capacity,const char *message) noexcept {
    if(!buffer||!capacity)return;
    const size_t n=std::min(capacity-1,std::strlen(message));
    std::memcpy(buffer,message,n);buffer[n]=0;
}
void clear(JSCHit *hit) noexcept {
    if(hit){*hit=JSCHit{};hit->fraction=1;}
}
void publish(const jsnowcollision::Hit &hit,JSCHit *output) noexcept {
    output->hit=hit.hit;output->kind=hit.kind;output->shape=hit.shape;
    output->source_node=hit.sourceNode;output->source_polygon=hit.sourcePolygon;
    output->fraction=hit.fraction;output->normal_x=hit.normal.x;
    output->normal_y=hit.normal.y;output->normal_z=hit.normal.z;
    output->primitive_tests=hit.primitiveTests;output->node_visits=hit.nodeVisits;
}
}
extern "C" JSCWorld *jsc_world_create(const void *bytes,size_t size,char *error,size_t capacity) {
    report(error,capacity,"");
    try {
        auto world=std::make_unique<JSCWorld>();std::string reason;
        if(!world->value.load(bytes,size,reason)){report(error,capacity,reason.c_str());return nullptr;}
        return world.release();
    }catch(...){report(error,capacity,"collision: C bridge creation exception");return nullptr;}
}
extern "C" void jsc_world_destroy(JSCWorld *world) { delete world; }
extern "C" uint32_t jsc_world_shapes(const JSCWorld *world) {
    return world?static_cast<uint32_t>(world->value.shapeCount()):0;
}
extern "C" int jsc_world_segment(const JSCWorld *world,const double from[3],const double to[3],
                                  JSCHit *output,char *error,size_t capacity) {
    // Copy before clearing output, so valid overlapping caller storage does
    // not silently replace input coordinates with the default hit value.
    jsnowcollision::Vec3 a{},b{};
    if(from)a={from[0],from[1],from[2]};
    if(to)b={to[0],to[1],to[2]};
    clear(output);report(error,capacity,"");
    if(!world||!from||!to||!output){report(error,capacity,"collision: null C query argument");return 0;}
    try {
        jsnowcollision::Hit hit;std::string reason;
        if(!world->value.cast(a,b,hit,reason)){report(error,capacity,reason.c_str());return 0;}
        publish(hit,output);
        return 1;
    }catch(...){clear(output);report(error,capacity,"collision: C bridge query exception");return 0;}
}
extern "C" int jsc_world_sphere_sweep(const JSCWorld *world,const double from[3],const double to[3],
                                       double radius,JSCHit *output,char *error,size_t capacity) {
    jsnowcollision::Vec3 a{},b{};
    if(from)a={from[0],from[1],from[2]};
    if(to)b={to[0],to[1],to[2]};
    clear(output);report(error,capacity,"");
    if(!world||!from||!to||!output){report(error,capacity,"collision: null C sweep argument");return 0;}
    try {
        jsnowcollision::Hit hit;std::string reason;
        if(!world->value.sweepSphere(a,b,radius,hit,reason)){report(error,capacity,reason.c_str());return 0;}
        publish(hit,output);return 1;
    }catch(...){clear(output);report(error,capacity,"collision: C bridge sweep exception");return 0;}
}
