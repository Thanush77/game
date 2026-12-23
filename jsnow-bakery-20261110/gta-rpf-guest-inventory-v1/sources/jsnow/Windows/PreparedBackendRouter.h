#ifndef JSNOW_PREPARED_BACKEND_ROUTER_H
#define JSNOW_PREPARED_BACKEND_ROUTER_H
#include "PreparedPE.h"

typedef struct { uint64_t base,bytes; } JNPreparedBackendRange;
typedef struct {
    JNPreparedBackend backend;
    JNPreparedBackendRange ranges[4];
    size_t range_count;
} JNPreparedBackendRoute;
typedef struct JNPreparedBackendRouter JNPreparedBackendRouter;
JNPreparedBackendRouter *jn_prepared_backend_router_create(const JNPreparedBackendRoute *,size_t);
JNPreparedBackend jn_prepared_backend_router_backend(JNPreparedBackendRouter *);
void jn_prepared_backend_router_destroy(JNPreparedBackendRouter *);
#endif
