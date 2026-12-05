// SPDX-License-Identifier: GPL-2.0-or-later
// Bounded USER state, separate from native Wine's pointer-bearing structures.
#ifndef PC_JF_WIN32_KERNEL_TYPES_H
#define PC_JF_WIN32_KERNEL_TYPES_H
#define JF_USER_CLASS_LIMIT 32
#define JF_USER_WINDOW_LIMIT 16
#define JF_USER_MESSAGE_LIMIT 64
#define JF_USER_NAME_LIMIT 256
#define JF_USER_PROC_LIMIT 128
typedef struct {
    unsigned live, atom, ansi, proc_index,builtin;
    uint16_t name[JF_USER_NAME_LIMIT];
    size_t name_chars;
    uint8_t definition[80];
} JFUserClass;
typedef struct {
    unsigned live, generation, class_index, thread, visible, destroying;
    int32_t x,y,width,height;
    uint32_t style,ex_style;
    uint64_t handle,instance,cookie;
    uint16_t title[JF_USER_NAME_LIMIT];
    size_t title_chars;
} JFUserWindow;
typedef struct {
    uint64_t hwnd,wparam,lparam;
    uint32_t message,time;
    int32_t x,y;
} JFUserMessage;
typedef struct {
    unsigned live,stock,type,generation,retired;
    uint32_t bytes;
    uint8_t data[92]; // Reviewed LOGBRUSH, LOGPEN, LOGFONTW, BITMAP or palette count.
} JFGdiObject;
typedef struct {
    uint64_t table;
    JFGdiObject objects[PC_JF_GDI_OBJECT_LIMIT];
} JFGdiState;
typedef struct {
    uint32_t width,height,dpi;
    unsigned initialized,next_atom,message_count,proc_count;
    uint64_t module,client_a[17],client_w[17],workers[11];
    uint64_t foreground,focus[PC_JF_THREAD_LIMIT],active[PC_JF_THREAD_LIMIT];
    JFUserClass classes[JF_USER_CLASS_LIMIT];
    JFUserWindow windows[JF_USER_WINDOW_LIMIT];
    JFUserMessage messages[JF_USER_MESSAGE_LIMIT];
    struct { uint64_t function;unsigned ansi; } procedures[JF_USER_PROC_LIMIT];
} JFUserState;
#endif
