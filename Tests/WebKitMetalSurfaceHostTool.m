// Public offscreen layer fixture. It does not supply an on-screen drawable.
#include "../PCGameRuntime/WebKitGuestEngine/MetalHost.h"
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import <QuartzCore/CAMetalLayer.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
@interface PCSurfaceFixture : NSObject
@property(retain) CAMetalLayer *layer;
@end
@implementation PCSurfaceFixture
- (void)dealloc { [_layer release];[super dealloc]; }
@end
static void *fixture_host;
static int32_t create_surface(void *context,uint64_t device,uint32_t width,uint32_t height,uint64_t *view,uint64_t *out_layer) {
    // Simulate a UI stats observer while a serialized create owns the host
    // mutex. It must report busy immediately, never deadlock the UI callback.
    char *busy=pc_webkit_metal_stats(fixture_host);if(busy){free(busy);return (int32_t)0xc0000001;}
    (void)context;PCSurfaceFixture *owner=[[PCSurfaceFixture alloc] init];CAMetalLayer *layer=[[CAMetalLayer alloc] init];
    layer.device=(id<MTLDevice>)(uintptr_t)device;layer.pixelFormat=MTLPixelFormatBGRA8Unorm;
    layer.drawableSize=CGSizeMake(width,height);layer.contentsScale=1;layer.framebufferOnly=NO;layer.opaque=YES;
    owner.layer=layer;*view=(uint64_t)(uintptr_t)owner;*out_layer=(uint64_t)(uintptr_t)layer;return 0;
}
static int32_t detach_surface(void *context,uint64_t view) {(void)context;return [(id)(uintptr_t)view isKindOfClass:[PCSurfaceFixture class]]?0:(int32_t)0xc000000d;}
static int32_t properties(void *context,uint64_t value,int write,PCJitFreeMetalLayerProps *p) {
    (void)context;CAMetalLayer *layer=(CAMetalLayer *)(uintptr_t)value;
    if(write){layer.contentsScale=p->contents_scale;layer.drawableSize=CGSizeMake(p->drawable_width,p->drawable_height);
        layer.opaque=p->opaque;layer.framebufferOnly=p->framebuffer_only;layer.pixelFormat=(MTLPixelFormat)p->pixel_format;}
    else {*p=(PCJitFreeMetalLayerProps){.device=(uint64_t)(uintptr_t)layer.device,.contents_scale=layer.contentsScale,
        .drawable_width=layer.drawableSize.width,.drawable_height=layer.drawableSize.height,.opaque=layer.opaque,
        .display_sync_enabled=1,.framebuffer_only=layer.framebufferOnly,.pixel_format=(uint32_t)layer.pixelFormat};}
    return 0;
}
static int32_t next(void *c,uint64_t l,uint64_t *d,uint64_t *t,PCJitFreeMetalTextureInfo *info) {
    (void)c;(void)l;(void)info;*d=*t=0;return 0; // Explicit nil: no window/compositor in this fixture.
}
static int32_t present(void *c,uint64_t command,uint64_t drawable,double duration) {
    (void)c;(void)command;(void)drawable;(void)duration;return (int32_t)0xc0000002;
}
int main(void) {
    PCJitFreeMetalProvider p=pc_webkit_metal_public_provider();void *host=pc_webkit_metal_create(&p);if(!host)return 2;
    fixture_host=host;
    PCJitFreeMetalSurfaceProvider surface={NULL,create_surface,detach_surface,properties};
    PCJitFreeMetalPresentationProvider presentation={NULL,next,present};
    if(!pc_webkit_metal_enable_surfaces(host,&surface,&presentation))return 3;
    if(pc_webkit_metal_enable_surfaces(host,&surface,&presentation))return 4;
    char *line=NULL;size_t capacity=0;
    while(getline(&line,&capacity,stdin)>0) {
        char *reply=!strcmp(line,"stats\n")?pc_webkit_metal_stats(host):pc_webkit_metal_handle(host,line);
        puts(reply?reply:"{\"rejected\":true}");fflush(stdout);free(reply);
    }
    char *final=pc_webkit_metal_destroy(host);fprintf(stderr,"%s\n",final?final:"{}");free(final);free(line);return 0;
}
