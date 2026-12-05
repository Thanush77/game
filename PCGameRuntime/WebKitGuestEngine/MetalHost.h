// Copied-data WebKit adapter for the existing checked Metal bridge.
#ifndef PC_WEBKIT_METAL_HOST_H
#define PC_WEBKIT_METAL_HOST_H
#include "../../RuntimeDeviceProbe/JitFreeMetalBridge.h"
// A single session owns the bridge. Calls are serialized internally. JSON
// strings returned by these functions belong to the caller (free()). NULL
// means malformed/undeclared input; it never means successful GPU work.
void *pc_webkit_metal_create(const PCJitFreeMetalProvider *);
// Must bind before any guest operation. Window queries accept only the exact
// copied owned-window declaration attached to a validated create request.
int pc_webkit_metal_enable_surfaces(void *, const PCJitFreeMetalSurfaceProvider *,
                                  const PCJitFreeMetalPresentationProvider *);
char *pc_webkit_metal_handle(void *, const char *request_json);
char *pc_webkit_metal_stats(void *);
char *pc_webkit_metal_destroy(void *);
PCJitFreeMetalProvider pc_webkit_metal_public_provider(void);
// Independent public API readback for the isolated qualification harness.
char *pc_webkit_metal_device_evidence(void);
#endif
