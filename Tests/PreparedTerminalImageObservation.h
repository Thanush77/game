/* Bounded post-stop image reads. This diagnostic does not step the guest,
 * change protections, consult a backend, or supply replacement code. */
#ifndef JSNOW_TERMINAL_IMAGE_OBSERVATION_H
#define JSNOW_TERMINAL_IMAGE_OBSERVATION_H
#include "PreparedPE.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define JN_TERMINAL_IMAGE_BYTES 4096U
typedef struct {
    uint64_t address;
    size_t bytes;
    unsigned readable;
    uint8_t data[JN_TERMINAL_IMAGE_BYTES];
} JNTerminalImageObservation;

static int jn_terminal_image_capture(JNPreparedCPU *cpu, uint64_t address,
                                   size_t bytes, JNTerminalImageObservation *out) {
    if(!out)return 0;
    memset(out,0,sizeof(*out));out->address=address;out->bytes=bytes;
    if(!cpu || !cpu->context || !bytes || bytes>JN_TERMINAL_IMAGE_BYTES ||
       address<jn_prepared_base || address-jn_prepared_base>=jn_prepared_image_size ||
       bytes>jn_prepared_image_size-(address-jn_prepared_base))return 0;
    const uint8_t *source=jn_prepared_memory(cpu,address,bytes,0);
    if(!source)return 1; /* Valid request, but ordinary guest access denied. */
    memcpy(out->data,source,bytes);out->readable=1;return 1;
}

static void jn_terminal_image_print(const JNTerminalImageObservation *value) {
    printf("{\"address\":\"0x%llx\",\"bytes\":%zu,\"readable\":%s,\"hex\":\"",
           (unsigned long long)value->address,value->bytes,value->readable ? "true":"false");
    if(value->readable)for(size_t i=0;i<value->bytes;i++)printf("%02x",value->data[i]);
    printf("\"}");
}
#endif
