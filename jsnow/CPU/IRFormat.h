// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef JSNOW_IR_FORMAT_H
#define JSNOW_IR_FORMAT_H
#include <stdint.h>

// Internal, validated decoded data. Never executable and never deserialized
// with host pointers. Form IDs resolve to handlers compiled into the app.
// Zero form uses the original checked operation and its cold metadata.
typedef struct {
    uint64_t value;
    uint16_t destination, source;
    uint8_t form, length, flags, reserved;
} JSnowIROperation;
enum { JSNOW_IR_IMMEDIATE = 1, JSNOW_IR_BACK_EDGE = 2 };
_Static_assert(sizeof(JSnowIROperation) == 16, "compact operation is 16 bytes");
#endif
