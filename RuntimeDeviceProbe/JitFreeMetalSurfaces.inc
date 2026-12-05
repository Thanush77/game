// SPDX-License-Identifier: GPL-2.0-or-later
// Included after ownership helpers. Synchronous on the serialized guest thread.
static int surface_range(const PCJitFreeMetalGuestMemory *m,uint64_t a,size_t n,unsigned mode) {
    return a && a<=UINT64_MAX-n && m->access(m->context,a,n,mode);
}
static int valid_layer_props(const PCJitFreeMetalLayerProps *p) {
    return isfinite(p->contents_scale) && p->contents_scale>0 && p->contents_scale<=8 &&
        isfinite(p->drawable_width) && p->drawable_width>=1 && p->drawable_width<=4096 &&
        isfinite(p->drawable_height) && p->drawable_height>=1 && p->drawable_height<=4096 &&
        p->drawable_width==floor(p->drawable_width) && p->drawable_height==floor(p->drawable_height) &&
        p->opaque<=1 && p->display_sync_enabled<=1 && p->framebuffer_only<=1 &&
        (p->pixel_format==80 || p->pixel_format==81 || p->pixel_format==115);
}
// WMTQueryDisplaySettingForLayer is a void Windows thunk: it copies every
// output even if the Unix call fails. Leaving version untouched makes random
// stack contents look like display changes and invalidates DXMT's present PSO.
// This renderer exposes an SDR layer; version zero means no desktop override,
// as in upstream's TARGET_OS_IOS path. HDR metadata is unused in that mode.
static int32_t surface_display_setting(PCJitFreeMetalBridge *b,uint64_t address,
                                      const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    typedef struct { uint64_t layer,version,colorspace,metadata;float edr,potential_edr; } DisplaySetting;
    DisplaySetting a;
    _Static_assert(sizeof(a)==40,"AMD64 display setting frame");
    _Static_assert(offsetof(DisplaySetting,metadata)==24,"AMD64 metadata offset");
    if(!surface_range(m,address,sizeof(a),PC_JF_METAL_READ) ||
       !surface_range(m,address+8,sizeof(a)-8,PC_JF_METAL_WRITE)) {
        b->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    int32_t error=m->read(m->context,address,&a,sizeof(a));if(error)return error;
    Object *layer=by_handle(b,a.layer);
    if(!layer || layer->kind!=WINDOW_LAYER || (!layer->references && !layer->internal_references)) {
        b->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
    }
    a.version=0;a.colorspace=0;a.edr=1.0f;a.potential_edr=1.0f;
    // One checked publication; preserve the input layer and metadata pointer.
    *status=SUCCESS;
    return m->write(m->context,address+8,(const uint8_t *)&a+8,sizeof(a)-8);
}
static int32_t surface_call(PCJitFreeMetalBridge *b,uint32_t code,uint64_t address,
                             const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    if(code==101)return surface_display_setting(b,address,m,status);
    uint64_t a[4]={0};size_t bytes=pc_jf_metal_argument_bytes(code);
    if(!surface_range(m,address,bytes,PC_JF_METAL_READ) ||
       (code==72 && !surface_range(m,address+16,16,PC_JF_METAL_WRITE))) {
        b->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    int32_t error=m->read(m->context,address,a,bytes);if(error)return error;
    if(code==72) {
        uint32_t width=0,height=0;
        if(!b->window_query || !b->window_query(b->window_context,a[0],&width,&height)) {
            b->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
        }
        if(!width || !height || width>4096 || height>4096) { *status=INVALID_PARAMETER;return 0; }
        Object *device=by_handle(b,a[1]);
        if(!device || device->kind!=DEVICE || (!device->references && !has_owners(device))) {
            b->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
        }
        unsigned free_slots=0;
        for(unsigned i=0;i<b->limit;i++)free_slots+=b->objects[i].kind==0;
        if(free_slots<2) { *status=INSUFFICIENT_RESOURCES;return 0; }
        *status=retain_dependency(b,device);if(*status)return 0;
        uint64_t device_lease=device->handle,view_native=0,layer_native=0;
        b->stats.native_calls++;
        *status=(uint32_t)b->surfaces.create(b->surfaces.context,device->native,width,height,&view_native,&layer_native);
        if(*status) { b->stats.provider_failures++;(void)release_dependency(b,&device_lease);return 0; }
        // The signed provider contract requires two fresh independent objects.
        // Keep unexpected native results out of guest memory and balance +1s.
        if(!view_native || !layer_native || view_native==layer_native ||
           by_native(b,view_native) || by_native(b,layer_native)) {
            if(view_native)(void)b->surfaces.detach(b->surfaces.context,view_native);
            uint64_t native[2]={view_native,layer_native};
            for(unsigned i=0;i<2;i++)if(native[i]) { b->stats.native_references++;(void)native_reference(b,1,native[i],1); }
            (void)release_dependency(b,&device_lease);*status=UNSUCCESSFUL;return 0;
        }
        Object *view=NULL,*layer=NULL;
        *status=register_factory_result(b,free_object(b),view_native,WINDOW_VIEW,&view);
        if(view)view->render_state=1;
        uint32_t layer_status=register_factory_result(b,free_object(b),layer_native,WINDOW_LAYER,&layer);
        if(!*status)*status=layer_status;
        if(layer) { layer->parent_handle=device_lease;device_lease=0;layer->device_identity=device->native; }
        if(*status) {
            rollback_immutable_result(b,view);rollback_immutable_result(b,layer);
            (void)release_dependency(b,&device_lease);return 0;
        }
        // Layer is borrowed by the original DXMT ABI; its +1 belongs to view.
        layer->references=0;layer->internal_references=1;view->parent_handle=layer->handle;
        uint64_t handles[2]={view->handle,layer->handle};
        error=m->write(m->context,address+16,handles,sizeof(handles));
        if(error)rollback_immutable_result(b,view);
        else b->stats.window_surface_create_calls++;
        return error;
    }
    Object *object=by_handle(b,a[0]);
    if(!object || (!object->references && !object->internal_references) ||
       object->kind!=(code==73 ? WINDOW_VIEW : WINDOW_LAYER)) {
        b->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
    }
    if(code==73) { *status=release_owned(b,object,0);return 0; }
    if(!surface_range(m,a[1],sizeof(PCJitFreeMetalLayerProps),code==70 ? PC_JF_METAL_READ : PC_JF_METAL_WRITE)) {
        b->stats.rejected_pointers++;*status=ACCESS_VIOLATION;return 0;
    }
    PCJitFreeMetalLayerProps props={0};
    if(code==70) {
        error=m->read(m->context,a[1],&props,sizeof(props));if(error)return error;
        Object *device=by_handle(b,props.device);
        if(!device || device->kind!=DEVICE || device->native!=object->device_identity) {
            b->stats.rejected_handles++;*status=INVALID_HANDLE;return 0;
        }
        if(!valid_layer_props(&props)) { *status=INVALID_PARAMETER;return 0; }
        props.device=device->native;props.padding=0;
    }
    b->stats.native_calls++;
    *status=(uint32_t)b->surfaces.properties(b->surfaces.context,object->native,code==70,&props);
    if(*status) { b->stats.provider_failures++;return 0; }
    if(code==71) {
        Object *device=by_native(b,props.device);
        if(!device || device->kind!=DEVICE || props.device!=object->device_identity || !valid_layer_props(&props)) {
            *status=UNSUCCESSFUL;return 0;
        }
        props.device=device->handle;props.padding=0;
        error=m->write(m->context,a[1],&props,sizeof(props));
    }
    if(!error)b->stats.layer_property_calls++;
    return error;
}
