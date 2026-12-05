// SPDX-License-Identifier: MIT
#pragma once
int jn_cpu_verify(const char *mappedOriginalWineImage, unsigned crcEntry,
                  unsigned compareEntry, const char *reportPath);
int jn_cpu_debugger_state(void);
