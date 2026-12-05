#ifndef JSNOW_PREPARED_GRAPHICS_BACKEND_H
#define JSNOW_PREPARED_GRAPHICS_BACKEND_H
#include "../Windows/PreparedPE.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct JNPreparedGraphics JNPreparedGraphics;
typedef struct {
    unsigned draws,presents,captured_frames,unique_frames,live_handles,shader_cache_hits;
    char failure[256];
} JNPreparedGraphicsStats;
JNPreparedGraphics *jn_prepared_graphics_create(const char *shader_cache);
JNPreparedBackend jn_prepared_graphics_backend(JNPreparedGraphics *);
void jn_prepared_graphics_stats(JNPreparedGraphics *,JNPreparedGraphicsStats *);
int jn_prepared_graphics_write_report(JNPreparedGraphics *,const char *);
void jn_prepared_graphics_destroy(JNPreparedGraphics *);
#ifdef __cplusplus
}
#endif
#endif
