#ifndef PC_INTERPRETER_PROBE_H
#define PC_INTERPRETER_PROBE_H
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint32_t offset, size, protection;
} PCGuestSection;

typedef struct {
    int status, engine_error, exit_code;
    uint32_t computed, written, output_size, calls;
    uint64_t instructions;
    char output[4097];
} PCInterpreterResult;
const char *pc_interpreter_output(const PCInterpreterResult *result);

// A bounded console ABI adapter, not Wine. Unknown imports must be rejected
// by the caller; offsets are GetStdHandle, WriteFile, ExitProcess in that order.
void pc_interpret_console(const uint8_t *image, size_t length, uint64_t base,
                          uint32_t entry, const uint32_t *iat,
                          const PCGuestSection *sections, size_t section_count,
                          uint32_t result_rva, uint32_t written_rva,
                          PCInterpreterResult *result);
#endif
