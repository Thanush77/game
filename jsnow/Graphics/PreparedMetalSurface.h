#ifndef JSNOW_PREPARED_METAL_SURFACE_H
#define JSNOW_PREPARED_METAL_SURFACE_H
#ifdef __OBJC__
#import <UIKit/UIKit.h>
#import <Metal/Metal.h>
#ifdef __cplusplus
extern "C" {
#endif
UIView *jn_prepared_metal_surface_create(void);
int jn_prepared_metal_surface_active(void);
int jn_prepared_metal_surface_begin(void);
// Accepted request: 1..120. Thermal/Low Power Mode and the display may cap it.
int jn_prepared_metal_surface_set_frame_limit(unsigned);
int jn_prepared_metal_surface_present(id<MTLTexture>,id<MTLCommandQueue>,unsigned);
int jn_prepared_metal_surface_write_report(const char *);
#ifdef __cplusplus
}
#endif
#endif
#endif
