// SPDX-License-Identifier: GPL-2.0-or-later
// Copied-memory foundation qualified by 189 ASan/UBSan instrumented-provider checks.
// Does not implement JSON transport, handle metadata, real SM50 or graphics.
#include "WebKitShaderSnapshots.h"
#include <stdlib.h>
#include <string.h>
enum { MAX_INPUTS = 16, MAX_OUTPUTS = 4, MAX_TRANSFER = 16 * 1024 * 1024 + 512 };
typedef struct {
    uint64_t address;
    size_t bytes, written;
    uint8_t *data, *prior;
} Span;
struct PCWKShaderSnapshots {
    size_t input_count, output_count;
    int finished;
    Span input[MAX_INPUTS], output[MAX_OUTPUTS];
};
static int valid(uint64_t address, size_t bytes)
{
    return address && bytes && bytes <= MAX_TRANSFER && address <= UINT64_MAX - bytes;
}
static int overlap(uint64_t a, size_t an, uint64_t b, size_t bn)
{
    return a < b + bn && b < a + an;
}
static const Span *find(const Span *spans, size_t count, uint64_t address, size_t bytes)
{
    if (!address || address > UINT64_MAX - bytes) return NULL;
    for (size_t i = 0; i < count; i++) {
        const Span *s = &spans[i];
        if (address >= s->address && address - s->address <= s->bytes &&
            bytes <= s->bytes - (size_t)(address - s->address)) return s;
    }
    return NULL;
}
void pc_wk_shader_snapshots_destroy(PCWKShaderSnapshots *s)
{
    if (!s) return;
    for (size_t i = 0; i < s->input_count; i++) free(s->input[i].data);
    for (size_t i = 0; i < s->output_count; i++) {
        free(s->output[i].data); free(s->output[i].prior);
    }
    free(s);
}
PCWKShaderSnapshots *pc_wk_shader_snapshots_create(const PCWKShaderInput *input, size_t ni,
    const PCWKShaderOutput *output, size_t no)
{
    if (!input || !ni || ni > MAX_INPUTS || no > MAX_OUTPUTS || (no && !output)) return NULL;
    size_t total = 0;
    // Preflight all arithmetic/disjointness before the first allocation.
    for (size_t i = 0; i < ni; i++) {
        if (!input[i].data || !valid(input[i].address, input[i].bytes) ||
            input[i].bytes > MAX_TRANSFER - total) return NULL;
        total += input[i].bytes;
        for (size_t j = 0; j < i; j++)
            if (overlap(input[i].address, input[i].bytes, input[j].address, input[j].bytes)) return NULL;
    }
    for (size_t i = 0; i < no; i++) {
        if (!valid(output[i].address, output[i].bytes) || output[i].bytes > MAX_TRANSFER - total) return NULL;
        total += output[i].bytes;
        for (size_t j = 0; j < i; j++)
            if (overlap(output[i].address, output[i].bytes, output[j].address, output[j].bytes)) return NULL;
    }
    PCWKShaderSnapshots *s = calloc(1, sizeof(*s));
    if (!s) return NULL;
    s->input_count = ni; s->output_count = no;
    for (size_t i = 0; i < ni; i++) {
        Span *d = &s->input[i];
        d->address = input[i].address; d->bytes = input[i].bytes;
        d->data = malloc(d->bytes);
        if (!d->data) goto failed;
        memcpy(d->data, input[i].data, d->bytes);
    }
    for (size_t i = 0; i < no; i++) {
        Span *d = &s->output[i];
        d->address = output[i].address; d->bytes = output[i].bytes;
        const Span *prior = find(s->input, ni, d->address, d->bytes);
        if (!prior) goto failed;
        d->data = malloc(d->bytes); d->prior = malloc(d->bytes);
        if (!d->data || !d->prior) goto failed;
        memcpy(d->prior, prior->data + (size_t)(d->address - prior->address), d->bytes);
        memcpy(d->data, d->prior, d->bytes);
    }
    return s;
failed:
    pc_wk_shader_snapshots_destroy(s); return NULL;
}
static int access_memory(void *context, uint64_t address, size_t bytes, uint32_t permission)
{
    PCWKShaderSnapshots *s = context;
    if (!s || s->finished || !permission || (permission & ~3u)) return 0;
    if ((permission & PC_JF_METAL_READ) && !find(s->input, s->input_count, address, bytes)) return 0;
    if ((permission & PC_JF_METAL_WRITE) && !find(s->output, s->output_count, address, bytes)) return 0;
    return 1;
}
static int32_t read_memory(void *context, uint64_t address, void *destination, size_t bytes)
{
    PCWKShaderSnapshots *s = context;
    if (!s || s->finished || (!destination && bytes)) return (int32_t)UINT32_C(0xc0000005);
    const Span *r = find(s->input, s->input_count, address, bytes);
    if (!r) return (int32_t)UINT32_C(0xc0000005);
    memcpy(destination, r->data + (size_t)(address - r->address), bytes); return 0;
}
static int32_t write_memory(void *context, uint64_t address, const void *source, size_t bytes)
{
    PCWKShaderSnapshots *s = context;
    if (!s || s->finished || (!source && bytes)) return (int32_t)UINT32_C(0xc0000005);
    const Span *found = find(s->output, s->output_count, address, bytes);
    if (!found) return (int32_t)UINT32_C(0xc0000005);
    Span *r = &s->output[(size_t)(found - s->output)];
    const size_t offset = (size_t)(address - r->address);
    // Declared outputs are written from their start or as a contiguous prefix;
    // do not encode unwritten holes as a successful partial string.
    if (offset > r->written) return (int32_t)UINT32_C(0xc0000005);
    memcpy(r->data + offset, source, bytes);
    if (offset + bytes > r->written) r->written = offset + bytes;
    return 0;
}
PCJitFreeMetalGuestMemory pc_wk_shader_snapshots_memory(PCWKShaderSnapshots *s)
{
    return (PCJitFreeMetalGuestMemory){s, access_memory, read_memory, write_memory};
}
void pc_wk_shader_snapshots_finish(PCWKShaderSnapshots *s, int32_t error, uint32_t status)
{
    if (!s || s->finished) return;
    if (error || status) for (size_t i = 0; i < s->output_count; i++) {
        memcpy(s->output[i].data, s->output[i].prior, s->output[i].bytes);
        s->output[i].written = s->output[i].bytes;
    }
    s->finished = 1;
}
int pc_wk_shader_snapshots_output(const PCWKShaderSnapshots *s, size_t index,
    const uint8_t **data, size_t *capacity, size_t *written)
{
    if (!s || !s->finished || index >= s->output_count || !data || !capacity || !written) return 0;
    const Span *r = &s->output[index];
    *data = r->data; *capacity = r->bytes; *written = r->written; return 1;
}
