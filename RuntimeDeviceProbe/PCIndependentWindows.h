// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_INDEPENDENT_WINDOWS_H
#define PC_INDEPENDENT_WINDOWS_H
#include <stddef.h>
#include <stdint.h>

// A separate interpreted Windows executable backend. Guest instructions are
// data; neither Wine DLLs nor FEX nor native executable guest pages are used.
// This initial API surface is insufficient for GTA or Direct3D.
enum PCIWFunction {
    PCIW_GET_TICK_COUNT64=1, PCIW_QUERY_PERFORMANCE_COUNTER,
    PCIW_QUERY_PERFORMANCE_FREQUENCY, PCIW_GET_MODULE_HANDLE_W,
    PCIW_GET_STD_HANDLE, PCIW_WRITE_FILE, PCIW_EXIT_PROCESS, PCIW_SLEEP,
    PCIW_REGISTER_CLASS_EX_W, PCIW_CREATE_WINDOW_EX_W, PCIW_SHOW_WINDOW,
    PCIW_UPDATE_WINDOW, PCIW_GET_CLIENT_RECT, PCIW_PEEK_MESSAGE_W,
    PCIW_TRANSLATE_MESSAGE, PCIW_DISPATCH_MESSAGE_W, PCIW_DEF_WINDOW_PROC_W,
    PCIW_POST_QUIT_MESSAGE, PCIW_GET_DC, PCIW_RELEASE_DC,
    PCIW_SET_DIBITS_TO_DEVICE, PCIW_GET_LAST_ERROR, PCIW_SET_LAST_ERROR,
    PCIW_CREATE_THREAD, PCIW_GET_CURRENT_THREAD_ID, PCIW_EXIT_THREAD,
    PCIW_RESUME_THREAD, PCIW_SUSPEND_THREAD, PCIW_WAIT_FOR_SINGLE_OBJECT,
    PCIW_GET_EXIT_CODE_THREAD, PCIW_CLOSE_HANDLE, PCIW_CREATE_EVENT_W,
    PCIW_SET_EVENT, PCIW_RESET_EVENT, PCIW_TLS_ALLOC, PCIW_TLS_FREE,
    PCIW_TLS_GET_VALUE, PCIW_TLS_SET_VALUE,
    PCIW_FUNCTION_LAST = PCIW_TLS_SET_VALUE
};
enum PCIWStatus {
    PCIW_OK=0, PCIW_INPUT=1, PCIW_ENGINE=2, PCIW_UNSUPPORTED=3,
    PCIW_GUEST_FAULT=4, PCIW_BUDGET=5, PCIW_HOST=6, PCIW_ABI=7
};
typedef struct { uint32_t offset, size, protection; } PCIWSection;
typedef struct { uint32_t iat_rva, function; } PCIWImport;
typedef struct {
    uint32_t template_rva, template_bytes, zero_fill_bytes, index_rva, alignment;
    const uint32_t *callback_rvas;
    size_t callback_count;
} PCIWStaticTLS; // index_rva==0 means absent, allowed only for an empty template.
typedef struct {
    const uint8_t *bytes;
    size_t size;
    uint64_t base;
    uint32_t entry_rva;
    const PCIWSection *sections;
    size_t section_count;
    const PCIWImport *imports;
    size_t import_count;
    const PCIWStaticTLS *static_tls;
} PCIWImage;

// Mirrors Win64 MSG. Hosts queue actual input, not guessed game state.
typedef struct {
    uint64_t hwnd;
    uint32_t message, padding;
    uint64_t w_param, l_param;
    uint32_t time;
    int32_t x, y;
    uint32_t private_value;
} PCIWMessage;
typedef struct {
    void *context;
    // Borrowed BGRA bytes are valid only for the duration of this callback.
    int (*present)(void *, uint32_t, uint32_t, uint32_t, const uint8_t *, size_t);
    // 1 = one actual input message, 0 = no input, -1 = host failure.
    int (*poll_input)(void *, PCIWMessage *);
    int (*console_write)(void *, const uint8_t *, size_t);
} PCIWProvider;
typedef struct {
    uint64_t instruction_limit;
    uint32_t wall_limit_ms;
} PCIWOptions;
typedef struct {
    uint32_t schema_version;
    int32_t status, engine_error;
    uint32_t exit_code, last_api, last_error;
    uint64_t api_calls, frames, callbacks, fault_address, fault_pc;
    uint64_t elapsed_us, first_frame_us;
    uint32_t native_guest_executable_pages;
    uint32_t threads_created, threads_exited, thread_switches;
    uint32_t wait_completions, wait_timeouts;
    uint32_t tls_initializations, tls_callbacks;
} PCIWResult;

// Synchronous worker-thread entry. A bounded Win64 PE may use the API catalog
// above. Unsupported APIs are rejected before entry, never success-stubbed.
int pc_independent_windows_run(const PCIWImage *, const PCIWProvider *,
                              const PCIWOptions *, PCIWResult *);
// Public process inspection only; -1 means the observation is unavailable.
int pc_independent_debugger_attached(void);
#endif
