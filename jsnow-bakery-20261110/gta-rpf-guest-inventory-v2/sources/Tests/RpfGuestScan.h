/* SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef JSNOW_RPF_GUEST_SCAN_H
#define JSNOW_RPF_GUEST_SCAN_H
#include <stdint.h>
#include <stddef.h>
typedef const uint8_t *(*JNRpfReadOnly)(void *,uint64_t,size_t);
/* Offline observer only. Read callback must enforce guest memory permissions.
 * Records fingerprints and guest addresses, never the referenced bytes.
 * Missing matches or a time-bound stop are observations, not decoder success. */
int jn_rpf_guest_scan(void *,JNRpfReadOnly,uint64_t,size_t,const char *,const char *,unsigned);
#endif
