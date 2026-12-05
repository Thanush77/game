/* Host-only bounded post-stop intake; no guest execution or protection change. */
#ifndef JSNOW_PREPARED_CONSTRUCTOR_INTAKE_H
#define JSNOW_PREPARED_CONSTRUCTOR_INTAKE_H
#include "PreparedTerminalImageObservation.h"
typedef struct { uint64_t address;size_t bytes; } JNConstructorRead;
#define JN_CONSTRUCTOR_READ_MAX 128U
#define JN_CONSTRUCTOR_READ_TOTAL (512U*1024U)
static int jn_constructor_intake_print(JNPreparedCPU *cpu,const JNConstructorRead *reads,size_t count) {
    if(!cpu || !cpu->context || !reads || !count || count>JN_CONSTRUCTOR_READ_MAX)return 0;
    size_t total=0;
    for(size_t i=0;i<count;i++) {
        if(!reads[i].bytes || reads[i].bytes>JN_TERMINAL_IMAGE_BYTES ||
           reads[i].bytes>JN_CONSTRUCTOR_READ_TOTAL-total)return 0;
        total+=reads[i].bytes;
    }
    printf(",\"constructorIntakeAtStop\":{\"requestCount\":%zu,\"requestedBytes\":%zu,\"windows\":[",count,total);
    for(size_t i=0;i<count;i++) {
        JNTerminalImageObservation observation;
        int admitted=jn_terminal_image_capture(cpu,reads[i].address,reads[i].bytes,&observation);
        printf("%s{\"requestAdmitted\":%s,\"window\":",i ? ",":"",admitted ? "true":"false");
        jn_terminal_image_print(&observation);putchar('}');
    }
    printf("]}");return 1;
}
#endif
