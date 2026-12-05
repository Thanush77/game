// SPDX-License-Identifier: GPL-2.0-or-later
// The guest's logical pool owns borrowed drawables/textures across separate
// native autorelease pools. No native NSAutoreleasePool crosses guest threads.
static Object *presentation_top_pool(PCJitFreeMetalBridge *b,uint64_t thread) {
    Object *top=NULL;
    for(unsigned i=0;i<b->limit;i++) {
        Object *o=&b->objects[i];
        if(o->kind==AUTORELEASE_POOL && o->pool_thread==thread && (!top || o->handle>top->handle))top=o;
    }
    return top;
}
// Command buffers and encoders are +0 autoreleased results upstream
// (winemetal_unix.c); DXMT keeps encoders in non-owning wrappers and retains a
// command buffer explicitly while a chunk needs it. Created inside a guest
// pool, the factory reference becomes that pool's lease and ends at drain, so
// per-frame objects no longer accumulate until the handle table is exhausted.
static void presentation_pool_lease(PCJitFreeMetalBridge *b,Object *o) {
    Object *pool=presentation_top_pool(b,b->guest_thread);
    if(!pool || !o || o->references!=1 || o->pool_handle)return;
    o->references=0;o->internal_references++;o->pool_handle=pool->handle;
}
static uint32_t presentation_drain_pool(PCJitFreeMetalBridge *b,Object *pool) {
    // Encoders hold command-buffer dependencies and textures hold drawable
    // dependencies, so dependents lose their pool leases first; explicit guest
    // retains and in-flight dependencies may survive the drain.
    const unsigned kinds[]={RENDER_ENCODER,BLIT_ENCODER,TEXTURE,DRAWABLE,LOG_CONTAINER,COMMAND_BUFFER,NATIVE_STRING};uint32_t first=0;
    for(unsigned k=0;k<sizeof(kinds)/sizeof(kinds[0]);k++)for(unsigned i=0;i<b->limit;i++) {
        Object *o=&b->objects[i];
        if(o->kind!=kinds[k] || o->pool_handle!=pool->handle)continue;
        uint32_t s=native_reference(b,1,o->native,1);
        if(s) { if(!first)first=s;continue; }
        if(o->kind==DRAWABLE && !o->presented)b->stats.unpresented_drawables_drained++;
        o->pool_handle=0;o->internal_references--;
        s=o->kind==NATIVE_STRING?retire_device_if_unused(b,o):retire_plain_if_unused(b,o);if(s && !first)first=s;
    }
    if(first)return first; // Failed leases remain attached and retryable.
    b->stats.pools_drained++;retire_object(b,pool);return 0;
}
uint32_t pc_jf_metal_drain_thread(PCJitFreeMetalBridge *b,uint64_t thread) {
    if(!b)return 0;
    for(unsigned n=0;n<b->limit;n++) {
        Object *pool=presentation_top_pool(b,thread);if(!pool)return 0;
        uint32_t s=presentation_drain_pool(b,pool);if(s)return s;
    }
    return UNSUCCESSFUL;
}
static int presentation_is_pool(PCJitFreeMetalBridge *b,uint64_t a,const PCJitFreeMetalGuestMemory *m) {
    uint64_t handle=0;
    if(!surface_range(m,a,8,PC_JF_METAL_READ) || m->read(m->context,a,&handle,8))return 0;
    Object *o=by_handle(b,handle);return o && o->kind==AUTORELEASE_POOL;
}
static int32_t presentation_call(PCJitFreeMetalBridge *b,uint32_t code,uint64_t address,
    const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    uint64_t a[3]={0};size_t bytes=pc_jf_metal_argument_bytes(code);
    int output=code==10 || code==66 || code==67;size_t offset=code==10 ? 0 : 8;
    if(!surface_range(m,address,bytes,PC_JF_METAL_READ) ||
       (output && !surface_range(m,address+offset,8,PC_JF_METAL_WRITE))) {
        b->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    int32_t error=m->read(m->context,address,a,bytes);if(error)return error;
    if(code==10) {
        Object *slot=free_object(b),*top=presentation_top_pool(b,b->guest_thread);
        if(!b->guest_thread) { *status=INVALID_PARAMETER;return 0; }
        if(!slot || !initialize_object(b,slot,0,AUTORELEASE_POOL)) { *status=INSUFFICIENT_RESOURCES;return 0; }
        slot->pool_thread=b->guest_thread;slot->pool_parent=top ? top->handle : 0;
        error=m->write(m->context,address,&slot->handle,8);
        if(error)retire_object(b,slot);else b->stats.pools_created++;
        *status=0;return error;
    }
    Object *object=by_handle(b,a[0]);
    if(!object) { b->stats.rejected_handles++;*status=INVALID_HANDLE;return 0; }
    if(code==1) {
        if(object->kind!=AUTORELEASE_POOL || object->pool_thread!=b->guest_thread ||
           presentation_top_pool(b,b->guest_thread)!=object) { *status=INVALID_HANDLE;return 0; }
        *status=presentation_drain_pool(b,object);return 0;
    }
    if(code==66) {
        Object *texture=by_handle(b,object->drawable_texture);
        if(object->kind!=DRAWABLE || (!object->references && !object->internal_references) ||
           !texture || texture->kind!=TEXTURE || (!texture->references && !texture->internal_references)) {
            *status=INVALID_HANDLE;return 0;
        }
        *status=0;return m->write(m->context,address+8,&texture->handle,8);
    }
    if(code==47 || code==48) {
        Object *drawable=by_handle(b,a[1]);double duration=0;if(code==48)memcpy(&duration,&a[2],8);
        if(object->kind!=COMMAND_BUFFER || (!object->references && !object->internal_references) ||
           !drawable || drawable->kind!=DRAWABLE ||
           (!drawable->references && !drawable->internal_references) || object->device_identity!=drawable->device_identity) {
            *status=INVALID_HANDLE;return 0;
        }
        if(object->commit_state || object->render_state==1 || object->render_state==3 || drawable->presented ||
           !isfinite(duration) || duration<0 || duration>1) { *status=INVALID_PARAMETER;return 0; }
        b->stats.native_calls++;
        *status=(uint32_t)b->presentation.present(b->presentation.context,object->native,drawable->native,duration);
        if(*status)b->stats.provider_failures++;
        else { drawable->presented=1;b->stats.present_calls++; }
        return 0;
    }
    Object *pool=presentation_top_pool(b,b->guest_thread);
    if(object->kind!=WINDOW_LAYER || object->detached || (!object->references && !object->internal_references)) {
        *status=INVALID_HANDLE;return 0;
    }
    if(!pool) { *status=INVALID_PARAMETER;return 0; }
    unsigned available=0;for(unsigned i=0;i<b->limit;i++)available+=!b->objects[i].kind;
    if(available<2) { *status=INSUFFICIENT_RESOURCES;return 0; }
    // Acquire dependencies before the provider transfers its two references.
    *status=retain_dependency(b,object);if(*status)return 0;
    uint64_t layer_lease=object->handle,native_drawable=0,native_texture=0;
    PCJitFreeMetalTextureInfo info={0};b->stats.native_calls++;b->stats.drawable_calls++;
    *status=(uint32_t)b->presentation.next(b->presentation.context,object->native,&native_drawable,&native_texture,&info);
    if(*status) { b->stats.provider_failures++;(void)release_dependency(b,&layer_lease);return 0; }
    if(!native_drawable && !native_texture) {
        b->stats.drawable_nil_calls++;*status=release_dependency(b,&layer_lease);
        return *status ? 0 : m->write(m->context,address+8,&native_drawable,8);
    }
    if(!native_drawable || !native_texture || native_drawable==native_texture ||
       by_native(b,native_drawable) || by_native(b,native_texture) ||
       !pc_jf_metal_texture_payload_bytes(&info) || (info.layout&0xffffff)!=0x010102 || !(info.layout>>24&4)) {
        uint64_t native[2]={native_texture,native_drawable};
        for(unsigned i=0;i<2;i++)if(native[i]) { b->stats.native_references++;(void)native_reference(b,1,native[i],1); }
        (void)release_dependency(b,&layer_lease);*status=UNSUCCESSFUL;return 0;
    }
    Object *drawable=NULL,*texture=NULL;
    *status=register_factory_result(b,free_object(b),native_drawable,DRAWABLE,&drawable);
    if(drawable) { drawable->parent_handle=layer_lease;layer_lease=0;drawable->device_identity=object->device_identity; }
    uint32_t s=register_factory_result(b,free_object(b),native_texture,TEXTURE,&texture);if(!*status)*status=s;
    if(!*status)*status=retain_dependency(b,drawable);
    if(!*status) {
        texture->parent_handle=drawable->handle;texture->device_identity=object->device_identity;
        texture->width=info.width;texture->height=info.height;texture->texture_info=info;
        drawable->drawable_texture=texture->handle;
        error=m->write(m->context,address+8,&drawable->handle,8);
    }
    if(*status || error) {
        rollback_immutable_result(b,texture);rollback_immutable_result(b,drawable);
        (void)release_dependency(b,&layer_lease);return error;
    }
    drawable->references=0;drawable->internal_references++;drawable->pool_handle=pool->handle;
    texture->references=0;texture->internal_references=1;texture->pool_handle=pool->handle;
    return 0;
}
