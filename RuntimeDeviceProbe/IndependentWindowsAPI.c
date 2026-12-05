// SPDX-License-Identifier: GPL-2.0-or-later
#include "IndependentWindowsAPI.h"

#include <limits.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

// Win64 layouts and message/return semantics follow the Microsoft Win32 SDK:
// https://learn.microsoft.com/windows/win32/api/winuser/ns-winuser-wndclassexw
// https://learn.microsoft.com/windows/win32/api/winuser/ns-winuser-createstructw
// https://learn.microsoft.com/windows/win32/api/wingdi/nf-wingdi-setdibitstodevice
// Only this documented, bounded subset is implemented. There are no Wine,
// executable-memory, interpreter, private-platform or networking dependencies.

enum {
    ERROR_INVALID_HANDLE_ = 6, ERROR_NOT_ENOUGH_MEMORY_ = 8,
    ERROR_NOT_SUPPORTED_ = 50, ERROR_INVALID_PARAMETER_ = 87,
    ERROR_MOD_NOT_FOUND_ = 126, ERROR_NOACCESS_ = 998,
    ERROR_INVALID_WINDOW_HANDLE_ = 1400, ERROR_CANNOT_FIND_WND_CLASS_ = 1407,
    ERROR_CLASS_ALREADY_EXISTS_ = 1410,
    WM_CREATE_ = 1, WM_DESTROY_ = 2, WM_SIZE_ = 5, WM_PAINT_ = 15,
    WM_CLOSE_ = 16, WM_QUIT_ = 18, WM_SHOWWINDOW_ = 24,
    WM_NCCREATE_ = 129, WM_NCDESTROY_ = 130,
    WM_KEYDOWN_ = 256, WM_KEYUP_ = 257, WM_CHAR_ = 258,
    WM_SYSKEYDOWN_ = 260, WM_SYSKEYUP_ = 261, WM_SYSCHAR_ = 262,
    MAX_MESSAGES = 64, MAX_PENDING = 8, SCRATCH_STRIDE = 128,
    MAX_DIMENSION = 2048, MAX_CONSOLE_WRITE = 65536,
    PENDING_CREATE_NC = 1, PENDING_CREATE = 2,
    PENDING_SHOW = 3, PENDING_UPDATE = 4, PENDING_DISPATCH = 5,
    PENDING_CLOSE_DESTROY = 6, PENDING_CLOSE_NC = 7,
    PENDING_CREATE_ABORT_NC = 8, PENDING_CREATE_ABORT_DESTROY = 9
};
#define WINDOW_HANDLE UINT64_C(0xf001)
#define DC_HANDLE UINT64_C(0xf002)
#define STDOUT_HANDLE UINT64_C(0xf101)
#define STDERR_HANDLE UINT64_C(0xf102)
#define CLASS_ATOM UINT16_C(0xc001)
#define WS_POPUP_ UINT32_C(0x80000000)
#define WS_VISIBLE_ UINT32_C(0x10000000)
#define WS_CLIPCHILDREN_ UINT32_C(0x02000000)
#define WS_CLIPSIBLINGS_ UINT32_C(0x04000000)

typedef struct { uint32_t kind; uint64_t return_value, scratch; } Pending;
struct PCIWAPI {
    PCIWAPIConfig config;
    PCIWAPIStats stats;
    uint16_t class_name[256], title[256];
    uint64_t window_proc;
    uint32_t width, height, dc_references;
    int class_registered, window_alive, visible, paint_pending, creating;
    int quit_pending;
    uint32_t quit_code;
    uint8_t keys[256], caps_lock;
    PCIWMessage messages[MAX_MESSAGES];
    size_t message_count, pending_count;
    Pending pending[MAX_PENDING];
};

_Static_assert(sizeof(PCIWMessage) == 48, "Win64 MSG must be 48 bytes");

static uint16_t u16(const uint8_t *p) {
    return (uint16_t)((uint16_t)p[0] | (uint16_t)p[1] << 8);
}
static uint32_t u32(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 |
           (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}
static uint64_t u64(const uint8_t *p) {
    return (uint64_t)u32(p) | (uint64_t)u32(p + 4) << 32;
}
static void put32(uint8_t *p, uint32_t v) {
    for (unsigned i = 0; i < 4; ++i) p[i] = (uint8_t)(v >> (i * 8));
}
static void put64(uint8_t *p, uint64_t v) {
    for (unsigned i = 0; i < 8; ++i) p[i] = (uint8_t)(v >> (i * 8));
}
static int checked_range(uint64_t address, size_t size) {
    return address != 0 && size != 0 && (uint64_t)size <= UINT64_MAX - address;
}
static int access_guest(PCIWAPI *s, uint64_t a, size_t n, uint32_t flags) {
    return checked_range(a, n) &&
           s->config.memory.access(s->config.memory.context, a, n, flags) > 0;
}
static int read_guest(PCIWAPI *s, uint64_t a, void *p, size_t n) {
    return access_guest(s, a, n, PCIW_ACCESS_READ) &&
           s->config.memory.read(s->config.memory.context, a, p, n) > 0;
}
static int write_guest(PCIWAPI *s, uint64_t a, const void *p, size_t n) {
    return access_guest(s, a, n, PCIW_ACCESS_WRITE) &&
           s->config.memory.write(s->config.memory.context, a, p, n) > 0;
}
static void reply_return(PCIWAPIReply *r, uint64_t v) {
    memset(r, 0, sizeof(*r)); r->action = PCIW_API_RETURN; r->value = v;
}
static int reply_error(PCIWAPIReply *r, int status, uint64_t address) {
    memset(r, 0, sizeof(*r)); r->action = PCIW_API_ERROR;
    r->status = status; r->fault_address = address; return 0;
}
static int set_error(PCIWAPI *s, uint32_t error, PCIWAPIReply *r) {
    uint8_t b[4]; put32(b, error); s->stats.last_error = error;
    if (s->config.last_error_address &&
        !write_guest(s, s->config.last_error_address, b, sizeof(b)))
        return reply_error(r, PCIW_GUEST_FAULT, s->config.last_error_address);
    return 1;
}
static int fail(PCIWAPI *s, PCIWAPIReply *r, uint32_t error) {
    reply_return(r, 0); return set_error(s, error, r);
}
static int clock_ns(uint64_t *value) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) || t.tv_sec < 0 ||
        t.tv_nsec < 0 || t.tv_nsec >= 1000000000L ||
        (uint64_t)t.tv_sec > (UINT64_MAX - (uint64_t)t.tv_nsec) / UINT64_C(1000000000))
        return 0;
    *value = (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
    return 1;
}
static int wide_string(PCIWAPI *s, uint64_t address, uint16_t out[256]) {
    uint8_t b[2];
    memset(out, 0, 256 * sizeof(*out));
    if (!address || address & 1) return 0;
    for (size_t i = 0; i < 256; ++i) {
        if (address > UINT64_MAX - i * 2 || !read_guest(s, address + i * 2, b, 2))
            return 0;
        out[i] = u16(b);
        if (!out[i]) return 1;
    }
    return 0;
}
static int equal_wide(const uint16_t *a, const uint16_t *b) {
    for (size_t i = 0; i < 256; ++i) {
        if (a[i] != b[i]) return 0;
        if (!a[i]) return 1;
    }
    return 0;
}
static int same_ascii_case(const char *a, const char *b) {
    if (!a || !b) return 0;
    for (; *a && *b; ++a, ++b) {
        unsigned char x = (unsigned char)*a, y = (unsigned char)*b;
        if (x >= 'A' && x <= 'Z') x = (unsigned char)(x + 'a' - 'A');
        if (y >= 'A' && y <= 'Z') y = (unsigned char)(y + 'a' - 'A');
        if (x != y) return 0;
    }
    return *a == *b;
}

typedef struct { const char *dll, *name; uint32_t id; int arity; } Import;
static const Import imports[] = {
    {"kernel32.dll", "GetTickCount64", PCIW_GET_TICK_COUNT64, 0},
    {"kernel32.dll", "QueryPerformanceCounter", PCIW_QUERY_PERFORMANCE_COUNTER, 1},
    {"kernel32.dll", "QueryPerformanceFrequency", PCIW_QUERY_PERFORMANCE_FREQUENCY, 1},
    {"kernel32.dll", "GetModuleHandleW", PCIW_GET_MODULE_HANDLE_W, 1},
    {"kernel32.dll", "GetStdHandle", PCIW_GET_STD_HANDLE, 1},
    {"kernel32.dll", "WriteFile", PCIW_WRITE_FILE, 5},
    {"kernel32.dll", "ExitProcess", PCIW_EXIT_PROCESS, 1},
    {"kernel32.dll", "Sleep", PCIW_SLEEP, 1},
    {"user32.dll", "RegisterClassExW", PCIW_REGISTER_CLASS_EX_W, 1},
    {"user32.dll", "CreateWindowExW", PCIW_CREATE_WINDOW_EX_W, 12},
    {"user32.dll", "ShowWindow", PCIW_SHOW_WINDOW, 2},
    {"user32.dll", "UpdateWindow", PCIW_UPDATE_WINDOW, 1},
    {"user32.dll", "GetClientRect", PCIW_GET_CLIENT_RECT, 2},
    {"user32.dll", "PeekMessageW", PCIW_PEEK_MESSAGE_W, 5},
    {"user32.dll", "TranslateMessage", PCIW_TRANSLATE_MESSAGE, 1},
    {"user32.dll", "DispatchMessageW", PCIW_DISPATCH_MESSAGE_W, 1},
    {"user32.dll", "DefWindowProcW", PCIW_DEF_WINDOW_PROC_W, 4},
    {"user32.dll", "PostQuitMessage", PCIW_POST_QUIT_MESSAGE, 1},
    {"user32.dll", "GetDC", PCIW_GET_DC, 1},
    {"user32.dll", "ReleaseDC", PCIW_RELEASE_DC, 2},
    {"gdi32.dll", "SetDIBitsToDevice", PCIW_SET_DIBITS_TO_DEVICE, 12},
    {"kernel32.dll", "GetLastError", PCIW_GET_LAST_ERROR, 0},
    {"kernel32.dll", "SetLastError", PCIW_SET_LAST_ERROR, 1},
    {"kernel32.dll", "CreateThread", PCIW_CREATE_THREAD, 6},
    {"kernel32.dll", "GetCurrentThreadId", PCIW_GET_CURRENT_THREAD_ID, 0},
    {"kernel32.dll", "ExitThread", PCIW_EXIT_THREAD, 1},
    {"kernel32.dll", "ResumeThread", PCIW_RESUME_THREAD, 1},
    {"kernel32.dll", "SuspendThread", PCIW_SUSPEND_THREAD, 1},
    {"kernel32.dll", "WaitForSingleObject", PCIW_WAIT_FOR_SINGLE_OBJECT, 2},
    {"kernel32.dll", "GetExitCodeThread", PCIW_GET_EXIT_CODE_THREAD, 2},
    {"kernel32.dll", "CloseHandle", PCIW_CLOSE_HANDLE, 1},
    {"kernel32.dll", "CreateEventW", PCIW_CREATE_EVENT_W, 4},
    {"kernel32.dll", "SetEvent", PCIW_SET_EVENT, 1},
    {"kernel32.dll", "ResetEvent", PCIW_RESET_EVENT, 1},
    {"kernel32.dll", "TlsAlloc", PCIW_TLS_ALLOC, 0},
    {"kernel32.dll", "TlsFree", PCIW_TLS_FREE, 1},
    {"kernel32.dll", "TlsGetValue", PCIW_TLS_GET_VALUE, 1},
    {"kernel32.dll", "TlsSetValue", PCIW_TLS_SET_VALUE, 2}
};
int pc_independent_api_arity(uint32_t id) {
    for (size_t i = 0; i < sizeof(imports) / sizeof(imports[0]); ++i)
        if (imports[i].id == id) return imports[i].arity;
    return -1;
}
uint32_t pc_independent_api_resolve(const char *dll, const char *name) {
    if (!dll || !name) return 0;
    for (size_t i = 0; i < sizeof(imports) / sizeof(imports[0]); ++i)
        if (same_ascii_case(dll, imports[i].dll) && !strcmp(name, imports[i].name))
            return imports[i].id;
    return 0;
}
PCIWAPI *pc_independent_api_create(const PCIWAPIConfig *c) {
    if (!c || !c->image_base || !c->memory.read || !c->memory.write ||
        !c->memory.access || c->scratch_base & 7 || c->scratch_size < 1024 ||
        !checked_range(c->scratch_base, c->scratch_size) || c->max_sleep_ms > 1000)
        return NULL;
    PCIWAPI *s = (PCIWAPI *)calloc(1, sizeof(*s));
    if (!s) return NULL;
    s->config = *c;
    if (!s->config.max_sleep_ms) s->config.max_sleep_ms = 1000;
    if (!access_guest(s, c->scratch_base, 1024, PCIW_ACCESS_READ | PCIW_ACCESS_WRITE) ||
        (c->last_error_address &&
         !access_guest(s, c->last_error_address, 4, PCIW_ACCESS_READ | PCIW_ACCESS_WRITE))) {
        free(s); return NULL;
    }
    return s;
}
void pc_independent_api_destroy(PCIWAPI *s) { free(s); }
void pc_independent_api_stats(const PCIWAPI *s, PCIWAPIStats *out) {
    if (!out) return;
    if (s) *out = s->stats; else memset(out, 0, sizeof(*out));
}
int pc_independent_api_select_thread(PCIWAPI *s, uint64_t address) {
    uint8_t bytes[4];
    if (!s || !access_guest(s,address,4,PCIW_ACCESS_READ|PCIW_ACCESS_WRITE) ||
        !read_guest(s,address,bytes,4)) return 0;
    s->config.last_error_address=address; s->stats.last_error=u32(bytes); return 1;
}
static int valid_window(const PCIWAPI *s, uint64_t h) {
    return s->window_alive && h == WINDOW_HANDLE;
}
static int callback_reply(PCIWAPI *s, PCIWAPIReply *r, uint32_t message,
                          uint64_t wparam, uint64_t lparam) {
    if (!access_guest(s, s->window_proc, 1, PCIW_ACCESS_EXECUTE))
        return reply_error(r, PCIW_GUEST_FAULT, s->window_proc);
    memset(r, 0, sizeof(*r)); r->action = PCIW_API_CALLBACK;
    r->callback = s->window_proc; r->callback_args[0] = WINDOW_HANDLE;
    r->callback_args[1] = message; r->callback_args[2] = wparam;
    r->callback_args[3] = lparam; ++s->stats.callbacks; return 1;
}
static Pending *push_pending(PCIWAPI *s, PCIWAPIReply *r, uint32_t kind,
                              uint64_t return_value) {
    if (s->pending_count == MAX_PENDING) {
        reply_error(r, PCIW_BUDGET, 0); return NULL;
    }
    Pending *p = &s->pending[s->pending_count]; memset(p, 0, sizeof(*p));
    p->kind = kind; p->return_value = return_value;
    p->scratch = s->config.scratch_base + s->pending_count * SCRATCH_STRIDE;
    ++s->pending_count; return p;
}
static void abandon_window(PCIWAPI *s) {
    s->window_alive = s->creating = s->visible = s->paint_pending = 0;
    s->dc_references = 0; s->message_count = 0;
}
static void encode_message(const PCIWMessage *m, uint8_t b[48]) {
    memset(b, 0, 48); put64(b, m->hwnd); put32(b + 8, m->message);
    put64(b + 16, m->w_param); put64(b + 24, m->l_param);
    put32(b + 32, m->time); put32(b + 36, (uint32_t)m->x);
    put32(b + 40, (uint32_t)m->y); put32(b + 44, m->private_value);
}
static int read_message(PCIWAPI *s, uint64_t address, PCIWMessage *m) {
    uint8_t b[48];
    if (!read_guest(s, address, b, sizeof(b))) return 0;
    memset(m, 0, sizeof(*m)); m->hwnd = u64(b); m->message = u32(b + 8);
    m->w_param = u64(b + 16); m->l_param = u64(b + 24);
    m->time = u32(b + 32); m->x = (int32_t)u32(b + 36);
    m->y = (int32_t)u32(b + 40); m->private_value = u32(b + 44); return 1;
}
static int queue_message(PCIWAPI *s, const PCIWMessage *m) {
    if (s->message_count == MAX_MESSAGES) return 0;
    s->messages[s->message_count++] = *m; return 1;
}
static int poll_input(PCIWAPI *s, PCIWAPIReply *r) {
    if (!s->config.provider.poll_input || !s->window_alive) return 1;
    while (s->message_count < MAX_MESSAGES) {
        PCIWMessage m; memset(&m, 0, sizeof(m));
        int v = s->config.provider.poll_input(s->config.provider.context, &m);
        if (!v) return 1;
        if (v != 1) return reply_error(r, PCIW_HOST, 0);
        if (!m.hwnd) m.hwnd = WINDOW_HANDLE;
        if (m.hwnd != WINDOW_HANDLE ||
            (m.message != WM_KEYDOWN_ && m.message != WM_KEYUP_ &&
             m.message != WM_SYSKEYDOWN_ && m.message != WM_SYSKEYUP_ &&
             m.message != WM_CLOSE_) ||
            (m.message != WM_CLOSE_ && m.w_param > 255))
            return reply_error(r, PCIW_HOST, 0);
        if (!m.time) {
            uint64_t now;
            if (!clock_ns(&now)) return reply_error(r, PCIW_HOST, 0);
            m.time = (uint32_t)(now / UINT64_C(1000000));
        }
        (void)queue_message(s, &m);
    }
    return 1;
}
static int message_matches(const PCIWMessage *m, uint64_t hwnd,
                            uint32_t first, uint32_t last) {
    if (m->message == WM_QUIT_) return 1;
    if (hwnd == UINT64_MAX && m->hwnd) return 0;
    if (hwnd && hwnd != UINT64_MAX && hwnd != m->hwnd) return 0;
    return (!first && !last) || (m->message >= first && m->message <= last);
}
static void removed_key(PCIWAPI *s, const PCIWMessage *m) {
    if (m->w_param > 255) return;
    if (m->message == WM_KEYDOWN_ || m->message == WM_SYSKEYDOWN_) {
        if (m->w_param == 0x14 && !s->keys[0x14]) s->caps_lock ^= 1;
        s->keys[m->w_param] = 1;
    } else if (m->message == WM_KEYUP_ || m->message == WM_SYSKEYUP_)
        s->keys[m->w_param] = 0;
}
static int register_class(PCIWAPI *s, const uint64_t *a, PCIWAPIReply *r) {
    uint8_t b[80]; uint16_t name[256];
    if (!read_guest(s, a[0], b, sizeof(b))) return fail(s, r, ERROR_NOACCESS_);
    if (u32(b) != 80) return fail(s, r, ERROR_INVALID_PARAMETER_);
    if (u32(b + 4) & ~UINT32_C(0x0b) || u32(b + 16) || u32(b + 20) ||
        u64(b + 32) || u64(b + 40) || u64(b + 48) || u64(b + 56) || u64(b + 72))
        return fail(s, r, ERROR_NOT_SUPPORTED_);
    if (u64(b + 24) != s->config.image_base)
        return fail(s, r, ERROR_INVALID_PARAMETER_);
    if (!u64(b + 8) || !access_guest(s, u64(b + 8), 1, PCIW_ACCESS_EXECUTE) ||
        !wide_string(s, u64(b + 64), name)) return fail(s, r, ERROR_NOACCESS_);
    if (!name[0]) return fail(s, r, ERROR_INVALID_PARAMETER_);
    if (s->class_registered)
        return fail(s, r, equal_wide(name, s->class_name) ?
                    ERROR_CLASS_ALREADY_EXISTS_ : ERROR_NOT_SUPPORTED_);
    memcpy(s->class_name, name, sizeof(name)); s->window_proc = u64(b + 8);
    s->class_registered = 1; reply_return(r, CLASS_ATOM); return 1;
}
static int create_window(PCIWAPI *s, const uint64_t *a, PCIWAPIReply *r) {
    uint16_t name[256], title[256] = {0}; uint8_t b[80] = {0};
    uint32_t style = (uint32_t)a[3], width = (uint32_t)a[6], height = (uint32_t)a[7];
    if (s->window_alive || s->creating) return fail(s, r, ERROR_NOT_SUPPORTED_);
    if (!s->class_registered) return fail(s, r, ERROR_CANNOT_FIND_WND_CLASS_);
    if (a[1] != CLASS_ATOM &&
        (!wide_string(s, a[1], name) || !equal_wide(name, s->class_name)))
        return fail(s, r, ERROR_CANNOT_FIND_WND_CLASS_);
    if ((uint32_t)a[0] || !(style & WS_POPUP_) ||
        style & ~(WS_POPUP_ | WS_VISIBLE_ | WS_CLIPCHILDREN_ | WS_CLIPSIBLINGS_) ||
        a[8] || a[9]) return fail(s, r, ERROR_NOT_SUPPORTED_);
    if (a[10] != s->config.image_base || !width || !height ||
        width > MAX_DIMENSION || height > MAX_DIMENSION)
        return fail(s, r, ERROR_INVALID_PARAMETER_);
    if (a[2] && !wide_string(s, a[2], title)) return fail(s, r, ERROR_NOACCESS_);
    Pending *p = push_pending(s, r, PENDING_CREATE_NC, WINDOW_HANDLE);
    if (!p) return 0;
    // CREATESTRUCTW: pointer fields 0..31, five 32-bit values 32..51,
    // padding 52..55, name/class pointers 56/64, exstyle 72, size 80.
    put64(b, a[11]); put64(b + 8, a[10]); put64(b + 16, a[9]); put64(b + 24, a[8]);
    put32(b + 32, height); put32(b + 36, width);
    put32(b + 40, (uint32_t)a[5]); put32(b + 44, (uint32_t)a[4]);
    put32(b + 48, style); put64(b + 56, a[2]); put64(b + 64, a[1]);
    put32(b + 72, (uint32_t)a[0]);
    if (!write_guest(s, p->scratch, b, sizeof(b))) {
        --s->pending_count; return fail(s, r, ERROR_NOACCESS_);
    }
    s->window_alive = s->creating = 1; s->width = width; s->height = height;
    s->visible = !!(style & WS_VISIBLE_); s->paint_pending = 1;
    memcpy(s->title, title, sizeof(title));
    return callback_reply(s, r, WM_NCCREATE_, 0, p->scratch);
}
static int peek_message(PCIWAPI *s, const uint64_t *a, PCIWAPIReply *r) {
    uint32_t first = (uint32_t)a[2], last = (uint32_t)a[3], flags = (uint32_t)a[4];
    uint8_t b[48]; PCIWMessage m; size_t index = SIZE_MAX; int kind = 0;
    if (a[1] && a[1] != UINT64_MAX && !valid_window(s, a[1]))
        return fail(s, r, ERROR_INVALID_WINDOW_HANDLE_);
    if (flags & ~UINT32_C(3) || ((first || last) && first > last))
        return fail(s, r, ERROR_NOT_SUPPORTED_);
    if (!access_guest(s, a[0], sizeof(b), PCIW_ACCESS_WRITE))
        return fail(s, r, ERROR_NOACCESS_);
    if (!poll_input(s, r)) return 0;
    for (size_t i = 0; i < s->message_count; ++i)
        if (message_matches(&s->messages[i], a[1], first, last)) {
            m = s->messages[i]; index = i; kind = 1; break;
        }
    if (!kind && s->quit_pending) {
        memset(&m, 0, sizeof(m)); m.message = WM_QUIT_; m.w_param = s->quit_code; kind = 2;
    }
    if (!kind && s->window_alive && s->visible && s->paint_pending) {
        memset(&m, 0, sizeof(m)); m.hwnd = WINDOW_HANDLE; m.message = WM_PAINT_;
        if (message_matches(&m, a[1], first, last)) kind = 3;
    }
    if (!kind) { reply_return(r, 0); return 1; }
    encode_message(&m, b);
    if (!write_guest(s, a[0], b, sizeof(b))) return fail(s, r, ERROR_NOACCESS_);
    if (flags & 1) {
        if (kind == 1) {
            removed_key(s, &m);
            memmove(s->messages + index, s->messages + index + 1,
                    (s->message_count - index - 1) * sizeof(m)); --s->message_count;
        } else if (kind == 2) s->quit_pending = 0;
        // Paint remains pending until the guest validates it. DefWindowProc
        // performs that operation for this no-background-brush subset.
    }
    reply_return(r, 1); return 1;
}
static int translate_message(PCIWAPI *s, const uint64_t *a, PCIWAPIReply *r) {
    PCIWMessage m;
    if (!read_message(s, a[0], &m)) return fail(s, r, ERROR_NOACCESS_);
    if (m.message != WM_KEYDOWN_ && m.message != WM_KEYUP_ &&
        m.message != WM_SYSKEYDOWN_ && m.message != WM_SYSKEYUP_) {
        reply_return(r, 0); return 1;
    }
    if (m.w_param > 255) return fail(s, r, ERROR_INVALID_PARAMETER_);
    if (m.message == WM_KEYDOWN_ || m.message == WM_SYSKEYDOWN_) {
        uint32_t ch = 0, key = (uint32_t)m.w_param;
        int shift = s->keys[0x10] || s->keys[0xa0] || s->keys[0xa1];
        if (key >= 'A' && key <= 'Z') ch = (shift ^ s->caps_lock) ? key : key + 32;
        else if (key >= '0' && key <= '9')
            ch = shift ? (uint8_t)")!@#$%^&*("[key - '0'] : key;
        else if (key == 8 || key == 9 || key == 13 || key == 27 || key == 32) ch = key;
        if (ch) {
            m.message = m.message == WM_SYSKEYDOWN_ ? WM_SYSCHAR_ : WM_CHAR_;
            m.w_param = ch;
            if (!queue_message(s, &m)) return fail(s, r, ERROR_NOT_ENOUGH_MEMORY_);
        }
    }
    // Win32 returns nonzero for all four key messages, including arrow keys
    // that have no character translation. This is not a fabricated WM_CHAR.
    reply_return(r, 1); return 1;
}
static int set_dibits(PCIWAPI *s, const uint64_t *a, PCIWAPIReply *r) {
    uint8_t header[56]; size_t header_size = 40;
    uint32_t width = (uint32_t)a[3], height = (uint32_t)a[4];
    if (!s->window_alive || a[0] != DC_HANDLE || !s->dc_references)
        return fail(s, r, ERROR_INVALID_HANDLE_);
    if (!read_guest(s, a[10], header, header_size)) return fail(s, r, ERROR_NOACCESS_);
    uint32_t compression = u32(header + 16), bytes = u32(header + 20);
    if (u32(header) != 40 || u16(header + 12) != 1 || u16(header + 14) != 32 ||
        (compression != 0 && compression != 3) || u32(header + 32) ||
        (uint32_t)a[11] || (int32_t)a[1] || (int32_t)a[2] ||
        (int32_t)a[5] || (int32_t)a[6] || (uint32_t)a[7] ||
        width != s->width || height != s->height || (uint32_t)a[8] != height ||
        u32(header + 4) != width || (int32_t)u32(header + 8) != -(int32_t)height)
        return fail(s, r, ERROR_NOT_SUPPORTED_);
    size_t stride = (size_t)width * 4, size = stride * height;
    if (bytes && bytes < size) return fail(s, r, ERROR_INVALID_PARAMETER_);
    int rgba = 0;
    if (compression == 3) {
        header_size = 52;
        if (!read_guest(s, a[10], header, header_size)) return fail(s, r, ERROR_NOACCESS_);
        uint32_t red = u32(header + 40), green = u32(header + 44), blue = u32(header + 48);
        if (green != UINT32_C(0x0000ff00)) return fail(s, r, ERROR_NOT_SUPPORTED_);
        if (red == UINT32_C(0x00ff0000) && blue == UINT32_C(0x000000ff)) rgba = 0;
        else if (red == UINT32_C(0x000000ff) && blue == UINT32_C(0x00ff0000)) rgba = 1;
        else return fail(s, r, ERROR_NOT_SUPPORTED_);
    }
    if (!s->config.provider.present) return fail(s, r, ERROR_NOT_SUPPORTED_);
    if (!access_guest(s, a[9], size, PCIW_ACCESS_READ)) return fail(s, r, ERROR_NOACCESS_);
    uint8_t *pixels = (uint8_t *)malloc(size);
    if (!pixels) return fail(s, r, ERROR_NOT_ENOUGH_MEMORY_);
    if (!read_guest(s, a[9], pixels, size)) {
        free(pixels); return fail(s, r, ERROR_NOACCESS_);
    }
    for (size_t p = 0; p < size; p += 4) {
        if (rgba) { uint8_t t = pixels[p]; pixels[p] = pixels[p + 2]; pixels[p + 2] = t; }
        // 32-bit BI_RGB/BI_BITFIELDS supplies color, not AlphaBlend semantics.
        pixels[p + 3] = 255;
    }
    int presented = s->config.provider.present(s->config.provider.context,
                         width, height, (uint32_t)stride, pixels, size);
    free(pixels);
    if (presented != 1) return reply_error(r, PCIW_HOST, 0);
    ++s->stats.frames; s->paint_pending = 0; reply_return(r, height); return 1;
}

int pc_independent_api_dispatch(PCIWAPI *s, uint32_t id,
                                const uint64_t a[12], PCIWAPIReply *r) {
    if (!r) return 0;
    if (!s || !a) return reply_error(r, PCIW_INPUT, 0);
    reply_return(r, 0); ++s->stats.calls; s->stats.last_api = id;
    if (pc_independent_api_arity(id) < 0) return reply_error(r, PCIW_UNSUPPORTED, 0);
    if (id>=PCIW_CREATE_THREAD) {
        if (!s->config.kernel_call) return reply_error(r,PCIW_UNSUPPORTED,0);
        return s->config.kernel_call(s->config.kernel_context,id,a,r);
    }
    switch (id) {
    case PCIW_GET_TICK_COUNT64: {
        uint64_t now;
        if (!clock_ns(&now)) return reply_error(r, PCIW_HOST, 0);
        reply_return(r, now / UINT64_C(1000000)); return 1;
    }
    case PCIW_QUERY_PERFORMANCE_COUNTER:
    case PCIW_QUERY_PERFORMANCE_FREQUENCY: {
        uint64_t value = UINT64_C(1000000000); uint8_t b[8];
        if (id == PCIW_QUERY_PERFORMANCE_COUNTER && !clock_ns(&value))
            return reply_error(r, PCIW_HOST, 0);
        put64(b, value);
        if (!write_guest(s, a[0], b, 8)) return fail(s, r, ERROR_NOACCESS_);
        reply_return(r, 1); return 1;
    }
    case PCIW_GET_MODULE_HANDLE_W:
        if (a[0]) {
            uint16_t name[256];
            if (!wide_string(s, a[0], name)) return fail(s, r, ERROR_NOACCESS_);
            // Only the main image exists here; there are no pretend DLL modules.
            return fail(s, r, ERROR_MOD_NOT_FOUND_);
        }
        reply_return(r, s->config.image_base); return 1;
    case PCIW_GET_STD_HANDLE: {
        uint32_t kind = (uint32_t)a[0];
        if (kind != UINT32_C(0xfffffff6) && kind != UINT32_C(0xfffffff5) &&
            kind != UINT32_C(0xfffffff4)) {
            reply_return(r, UINT64_MAX); return set_error(s, ERROR_INVALID_PARAMETER_, r);
        }
        if (kind == UINT32_C(0xfffffff6) || !s->config.provider.console_write) {
            reply_return(r, 0); return 1;
        }
        reply_return(r, kind == UINT32_C(0xfffffff5) ? STDOUT_HANDLE : STDERR_HANDLE); return 1;
    }
    case PCIW_WRITE_FILE: {
        uint32_t count = (uint32_t)a[2]; uint8_t b[4] = {0};
        if (!a[3] || !write_guest(s, a[3], b, sizeof(b))) return fail(s, r, ERROR_NOACCESS_);
        if ((a[0] != STDOUT_HANDLE && a[0] != STDERR_HANDLE) ||
            !s->config.provider.console_write) return fail(s, r, ERROR_INVALID_HANDLE_);
        if (a[4]) return fail(s, r, ERROR_NOT_SUPPORTED_);
        if (count > MAX_CONSOLE_WRITE) return fail(s, r, ERROR_INVALID_PARAMETER_);
        if (!count) { reply_return(r, 1); return 1; }
        uint8_t *p = (uint8_t *)malloc(count);
        if (!p) return fail(s, r, ERROR_NOT_ENOUGH_MEMORY_);
        if (!read_guest(s, a[1], p, count)) { free(p); return fail(s, r, ERROR_NOACCESS_); }
        int v = s->config.provider.console_write(s->config.provider.context, p, count); free(p);
        if (v != 1) return reply_error(r, PCIW_HOST, 0);
        put32(b, count);
        if (!write_guest(s, a[3], b, sizeof(b))) return reply_error(r, PCIW_GUEST_FAULT, a[3]);
        reply_return(r, 1); return 1;
    }
    case PCIW_EXIT_PROCESS:
        r->action = PCIW_API_EXIT; r->exit_code = (uint32_t)a[0]; return 1;
    case PCIW_SLEEP:
        if ((uint32_t)a[0] > s->config.max_sleep_ms) return reply_error(r, PCIW_BUDGET, 0);
        r->action = PCIW_API_YIELD; r->sleep_ms = (uint32_t)a[0]; return 1;
    case PCIW_REGISTER_CLASS_EX_W: return register_class(s, a, r);
    case PCIW_CREATE_WINDOW_EX_W: return create_window(s, a, r);
    case PCIW_SHOW_WINDOW: {
        uint32_t command = (uint32_t)a[1];
        if (!valid_window(s, a[0])) return fail(s, r, ERROR_INVALID_WINDOW_HANDLE_);
        if (command != 0 && command != 1 && command != 4 && command != 5 &&
            command != 8 && command != 9) return fail(s, r, ERROR_NOT_SUPPORTED_);
        int old = s->visible, visible = command != 0;
        if (old == visible) { reply_return(r, (uint64_t)old); return 1; }
        if (!push_pending(s, r, PENDING_SHOW, (uint64_t)old)) return 0;
        s->visible = visible;
        if (visible) s->paint_pending = 1;
        return callback_reply(s, r, WM_SHOWWINDOW_, (uint64_t)visible, 0);
    }
    case PCIW_UPDATE_WINDOW:
        if (!valid_window(s, a[0])) return fail(s, r, ERROR_INVALID_WINDOW_HANDLE_);
        if (!s->paint_pending) { reply_return(r, 1); return 1; }
        if (!push_pending(s, r, PENDING_UPDATE, 1)) return 0;
        return callback_reply(s, r, WM_PAINT_, 0, 0);
    case PCIW_GET_CLIENT_RECT: {
        uint8_t b[16] = {0};
        if (!valid_window(s, a[0])) return fail(s, r, ERROR_INVALID_WINDOW_HANDLE_);
        put32(b + 8, s->width); put32(b + 12, s->height);
        if (!write_guest(s, a[1], b, sizeof(b))) return fail(s, r, ERROR_NOACCESS_);
        reply_return(r, 1); return 1;
    }
    case PCIW_PEEK_MESSAGE_W: return peek_message(s, a, r);
    case PCIW_TRANSLATE_MESSAGE: return translate_message(s, a, r);
    case PCIW_DISPATCH_MESSAGE_W: {
        PCIWMessage m;
        if (!read_message(s, a[0], &m)) return fail(s, r, ERROR_NOACCESS_);
        if (!m.hwnd || m.message == WM_QUIT_) { reply_return(r, 0); return 1; }
        if (!valid_window(s, m.hwnd)) return fail(s, r, ERROR_INVALID_WINDOW_HANDLE_);
        // WM_TIMER with lParam is a different callback signature, not WNDPROC.
        if (m.message == 0x113 && m.l_param) return fail(s, r, ERROR_NOT_SUPPORTED_);
        if (!push_pending(s, r, PENDING_DISPATCH, 0)) return 0;
        return callback_reply(s, r, m.message, m.w_param, m.l_param);
    }
    case PCIW_DEF_WINDOW_PROC_W: {
        uint32_t message = (uint32_t)a[1];
        if (!valid_window(s, a[0])) return fail(s, r, ERROR_INVALID_WINDOW_HANDLE_);
        if (message == WM_NCCREATE_) { reply_return(r, 1); return 1; }
        if (message == WM_PAINT_) s->paint_pending = 0;
        if (message == WM_CLOSE_) {
            if (!push_pending(s, r, PENDING_CLOSE_DESTROY, 0)) return 0;
            return callback_reply(s, r, WM_DESTROY_, 0, 0);
        }
        // With no menu, chrome, child controls or background brush, the
        // implemented creation/paint/input messages have a zero default result.
        if (message == WM_CREATE_ || message == WM_DESTROY_ || message == WM_NCDESTROY_ ||
            message == WM_SIZE_ || message == WM_PAINT_ || message == WM_SHOWWINDOW_ ||
            message == WM_KEYDOWN_ || message == WM_KEYUP_ || message == WM_CHAR_ ||
            message == WM_SYSKEYDOWN_ || message == WM_SYSKEYUP_ || message == WM_SYSCHAR_) {
            reply_return(r, 0); return 1;
        }
        return reply_error(r, PCIW_UNSUPPORTED, 0);
    }
    case PCIW_POST_QUIT_MESSAGE:
        s->quit_pending = 1; s->quit_code = (uint32_t)a[0]; reply_return(r, 0); return 1;
    case PCIW_GET_DC:
        if (!valid_window(s, a[0])) return fail(s, r, ERROR_INVALID_WINDOW_HANDLE_);
        if (s->dc_references == UINT32_MAX) return fail(s, r, ERROR_NOT_ENOUGH_MEMORY_);
        ++s->dc_references; reply_return(r, DC_HANDLE); return 1;
    case PCIW_RELEASE_DC:
        if (!valid_window(s, a[0]) || a[1] != DC_HANDLE || !s->dc_references)
            return fail(s, r, ERROR_INVALID_HANDLE_);
        --s->dc_references; reply_return(r, 1); return 1;
    case PCIW_SET_DIBITS_TO_DEVICE: return set_dibits(s, a, r);
    case PCIW_GET_LAST_ERROR:
        if (s->config.last_error_address) {
            uint8_t b[4];
            if (!read_guest(s, s->config.last_error_address, b, sizeof(b)))
                return reply_error(r, PCIW_GUEST_FAULT, s->config.last_error_address);
            s->stats.last_error = u32(b);
        }
        reply_return(r, s->stats.last_error); return 1;
    case PCIW_SET_LAST_ERROR:
        reply_return(r, 0); return set_error(s, (uint32_t)a[0], r);
    default: return reply_error(r, PCIW_UNSUPPORTED, 0);
    }
}

int pc_independent_api_resume_callback(PCIWAPI *s, uint64_t value, PCIWAPIReply *r) {
    if (!r) return 0;
    if (!s || !s->pending_count) return reply_error(r, PCIW_ABI, 0);
    Pending *p = &s->pending[s->pending_count - 1];
    switch (p->kind) {
    case PENDING_CREATE_NC:
        if (!s->window_alive) {
            --s->pending_count; s->creating = 0;
            return fail(s, r, ERROR_INVALID_WINDOW_HANDLE_);
        }
        if (!value) {
            p->kind = PENDING_CREATE_ABORT_NC;
            return callback_reply(s, r, WM_NCDESTROY_, 0, 0);
        }
        p->kind = PENDING_CREATE;
        return callback_reply(s, r, WM_CREATE_, 0, p->scratch);
    case PENDING_CREATE:
        if (!s->window_alive) {
            --s->pending_count; s->creating = 0;
            return fail(s, r, ERROR_INVALID_WINDOW_HANDLE_);
        }
        if (value == UINT64_MAX) {
            p->kind = PENDING_CREATE_ABORT_DESTROY;
            return callback_reply(s, r, WM_DESTROY_, 0, 0);
        }
        s->creating = 0; --s->pending_count; reply_return(r, WINDOW_HANDLE); return 1;
    case PENDING_CREATE_ABORT_DESTROY:
        p->kind = PENDING_CREATE_ABORT_NC;
        return callback_reply(s, r, WM_NCDESTROY_, 0, 0);
    case PENDING_CREATE_ABORT_NC:
        --s->pending_count; abandon_window(s);
        return fail(s, r, ERROR_INVALID_WINDOW_HANDLE_);
    case PENDING_CLOSE_DESTROY:
        p->kind = PENDING_CLOSE_NC;
        return callback_reply(s, r, WM_NCDESTROY_, 0, 0);
    case PENDING_CLOSE_NC:
        --s->pending_count; abandon_window(s); reply_return(r, 0); return 1;
    case PENDING_DISPATCH:
        --s->pending_count; reply_return(r, value); return 1;
    case PENDING_SHOW:
    case PENDING_UPDATE: {
        uint64_t result = p->return_value;
        --s->pending_count; reply_return(r, result); return 1;
    }
    default: return reply_error(r, PCIW_ABI, 0);
    }
}
