// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef JSNOW_COLLISION_WORLD_H
#define JSNOW_COLLISION_WORLD_H
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace jsnowcollision {
struct Vec3 { double x=0,y=0,z=0; };
enum class QueryMode { Indexed, FullScan }; // FullScan also supports offline verification.
struct Hit {
    bool hit=false;
    double fraction=1;
    Vec3 normal{};
    uint32_t shape=0,kind=0,sourceNode=0,sourcePolygon=0;
    uint64_t primitiveTests=0,nodeVisits=0;
};

// Prepare/load before publishing to query threads. Failed loads leave the
// prior world intact. Const queries allocate nothing and share no mutable state.
// Nominal point/segment intersections, not a rigid-body/character solver.
// Source metres/Z-up; endpoints count; inside a solid returns fraction zero.
// Triangle coplanar travel has no isolated surface crossing. No RAGE mask or
// margin inference: retained metadata belongs to the future title provider.
class World {
public:
    bool load(const void *bytes,size_t size,std::string &error);
    bool cast(Vec3 from,Vec3 to,Hit &hit,std::string &error,
              QueryMode mode=QueryMode::Indexed) const;
    // Continuous sphere translation against nominal triangles, spheres,
    // capsules, boxes and finite cylinders. Radius profile: [1e-6, 1e12] metres;
    // smaller scales reject rather than underflow. Stationary queries are
    // allowed. Touch/initial overlap returns fraction zero (not a penetration
    // depth). Normals point from the solid toward the sphere; inside a solid,
    // the normal is an explicit deterministic fallback, not a recovery vector.
    // Margins/masks are NOT applied. Cylinder distance/root searches are
    // bounded (96 iterations each), not physical response or a RAGE solver.
    bool sweepSphere(Vec3 from,Vec3 to,double radius,Hit &hit,std::string &error,
                     QueryMode mode=QueryMode::Indexed) const;
    size_t shapeCount() const { return shapes_.size(); }
    size_t nodeCount() const { return nodes_.size(); }
private:
    struct Shape { uint32_t kind,id,node,polygon; Vec3 p[4]; double radius,margin; };
    struct Node { Vec3 lo,hi; uint32_t end,first,count; };
    std::vector<Shape> shapes_;
    std::vector<Node> nodes_;
    bool parse(const uint8_t*,size_t,std::string&);
    static void bounds(const Shape&,Vec3&,Vec3&);
    static bool intersect(const Shape&,Vec3,Vec3,double&,Vec3&);
    static bool sweep(const Shape&,Vec3,Vec3,double,double&,Vec3&);
};
}
#endif
