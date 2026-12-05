// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <stdint.h>
typedef struct {
    void *context;
    // Called on the engine thread between bounded interpreter slices.
    // Nonzero requests orderly session cancellation and resource cleanup.
    int (*should_stop)(void *context);
    // Optional real native keyboard polling; no guest pointer crosses this
    // boundary. Null retains the previous unsupported-input behaviour.
    uint16_t (*read_async_key)(void *context, int32_t virtual_key);
} JSnowNativeControl;
int jsnow_native_run(int argc,char **argv,const JSnowNativeControl *);
int jsnow_native_stop_requested(void);
uint16_t jsnow_native_read_async_key(void *unused, int32_t virtual_key);
// One session owns this state. UI writes and engine reads are synchronized;
// destroy only after the engine and UI have released their references.
typedef struct JSnowNativeKeyboard JSnowNativeKeyboard;
JSnowNativeKeyboard *jsnow_native_keyboard_create(void);
void jsnow_native_keyboard_destroy(JSnowNativeKeyboard *);
void jsnow_native_keyboard_set(JSnowNativeKeyboard *, int32_t virtual_key, int down);
void jsnow_native_keyboard_reset(JSnowNativeKeyboard *);
uint16_t jsnow_native_keyboard_read(JSnowNativeKeyboard *, int32_t virtual_key);
// iOS's current per-process headroom; zero when unavailable on other hosts.
uint64_t jsnow_native_available_memory(void);
