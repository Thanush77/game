// Raw local SPICE/IOSurface display does not use GStreamer media plugins.
// Keep the client's required core initializer, with audio disabled explicitly
// by AndroidDisplay.m. No compressed video/audio support is claimed here.
#import <Foundation/Foundation.h>
#include <gst/gst.h>

void gst_ios_init(void) {
    static dispatch_once_t once;
    dispatch_once(&once, ^{ gst_init(NULL,NULL); });
}
