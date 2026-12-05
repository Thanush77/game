#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include "../ThirdParty/Compat/WineIOSRenderGate.h"
#include <assert.h>

/* Exercise the production Metal wrapper with observable queue/command-buffer
 * contracts. No GPU or iPhone execution is claimed by this host test. */
@interface TestCommandBuffer : NSObject
@property(nonatomic, retain) id commandQueue;
@property(nonatomic) MTLCommandBufferStatus status;
@property(nonatomic) unsigned commits;
@property(nonatomic) unsigned schedulingWaits;
@end
@implementation TestCommandBuffer
- (void)commit { self.commits++; self.status = MTLCommandBufferStatusCommitted; }
- (void)waitUntilScheduled {
    assert(self.commits == 1);
    self.schedulingWaits++;
    self.status = MTLCommandBufferStatusScheduled;
}
- (void)dealloc { [_commandQueue release]; [super dealloc]; }
@end

static TestCommandBuffer *buffer(id queue)
{
    TestCommandBuffer *result = [[[TestCommandBuffer alloc] init] autorelease];
    result.commandQueue = queue;
    return result;
}

int main(void)
{
    @autoreleasepool {
        id queue1 = [[[NSObject alloc] init] autorelease];
        id queue2 = [[[NSObject alloc] init] autorelease];
        pc_wine_render_enable(1);
        TestCommandBuffer *old = buffer(queue1), *last = buffer(queue1), *other = buffer(queue2);
        pc_wine_render_commit(old);
        pc_wine_render_commit(last);
        pc_wine_render_commit(other);
        pc_wine_render_set_active(0);
        assert(old.commits == 1 && last.commits == 1 && other.commits == 1);
        assert(old.schedulingWaits == 0 && last.schedulingWaits == 1 && other.schedulingWaits == 1);
        pc_wine_render_set_active(0);
        assert(last.schedulingWaits == 1 && other.schedulingWaits == 1);
        pc_wine_render_set_active(1);
        TestCommandBuffer *next = buffer(queue1);
        pc_wine_render_commit(next);
        pc_wine_render_set_active(0);
        assert(next.commits == 1 && next.schedulingWaits == 1 && last.schedulingWaits == 1);
        pc_wine_render_set_active(1);
        puts("PASS: actual Metal wrapper commits once, schedules latest buffers on every queue, repeated pause, resume and replacement");
    }
    return 0;
}
