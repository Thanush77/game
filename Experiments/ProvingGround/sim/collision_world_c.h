// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef JSNOW_COLLISION_WORLD_C_H
#define JSNOW_COLLISION_WORLD_C_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct JSCWorld JSCWorld;
typedef struct JSCHit {
    uint32_t hit,kind,shape,source_node,source_polygon,reserved;
    double fraction,normal_x,normal_y,normal_z;
    uint64_t primitive_tests,node_visits;
} JSCHit;

// Source metres, Z up. The payload is copied into a validated immutable world;
// callers can release its bytes after creation. Null means explicit rejection.
// Error buffers are optional; a nonempty buffer is always NUL-terminated.
// Create/destroy happen outside queries. Concurrent const queries are allowed;
// the caller owns the handle and must not destroy it while a query is running.
JSCWorld *jsc_world_create(const void *,size_t,char *error,size_t error_capacity);
void jsc_world_destroy(JSCWorld *);
uint32_t jsc_world_shapes(const JSCWorld *);
// 1 means a valid query, including a miss; 0 means an invalid query/world/output.
// On error the provided hit is cleared. This is a nominal segment query only;
// no character/vehicle solver, RAGE filters or contact response is implied.
int jsc_world_segment(const JSCWorld *,const double from[3],const double to[3],
                      JSCHit *,char *error,size_t error_capacity);
// Swept sphere, radius [1e-6, 1e12] source metres. Includes stationary overlap
// queries. Normal points toward the sphere; fraction zero includes initial
// touch/overlap and supplies no penetration depth/recovery. Nominal triangles,
// spheres, capsules, boxes and finite cylinders. No implicit margin/filter/
// solver or GTA behavior. Invalid queries clear the output and return zero.
int jsc_world_sphere_sweep(const JSCWorld *,const double from[3],const double to[3],
                          double radius,JSCHit *,char *error,size_t error_capacity);
#ifdef __cplusplus
}
#endif
#endif
