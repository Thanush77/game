#ifndef JSNOW_PREPARED_GDI_H
#define JSNOW_PREPARED_GDI_H
#include "PreparedPE.h"
typedef struct JNPreparedGDI JNPreparedGDI;
typedef struct {
    void *context;
    void (*present)(void *,const uint8_t *,unsigned,unsigned);
    void (*sleep)(void *,unsigned);
    uint64_t (*clock)(void *);
} JNPreparedGDIHooks;
JNPreparedGDI *jn_prepared_gdi_create(void);
void jn_prepared_gdi_destroy(JNPreparedGDI *);
void jn_prepared_gdi_hooks(JNPreparedGDI *,const JNPreparedGDIHooks *);
int jn_prepared_gdi_key(JNPreparedGDI *,unsigned);
int jn_prepared_gdi_key_state(JNPreparedGDI *,unsigned,int);
int jn_prepared_gdi_close(JNPreparedGDI *);
int jn_prepared_gdi_accepts(const JNPreparedImport *);
int jn_prepared_gdi_invoke(JNPreparedGDI *,JNPreparedCPU *,const JNPreparedImport *);
unsigned jn_prepared_gdi_frames(const JNPreparedGDI *);
int jn_prepared_gdi_draw_text(uint8_t *,unsigned,unsigned,int,int,const char *,size_t,uint32_t,int);
#endif
