// SPDX-License-Identifier: GPL-2.0-or-later
// Explicit game-rendering opt-in. Pinned public DXMT ABI, with every guest
// pointer snapshotted and every resource capability resolved before submission.
#define DXMT_NATIVE 1
#include "../ThirdParty/downloads/madeira/research/dxmt/src/winemetal/winemetal.h"
#undef DXMT_NATIVE
_Static_assert(sizeof(struct WMTRenderPassInfo)==sizeof(PCJitFreeMetalRenderPassInfo),"render ABI");
_Static_assert(sizeof(struct wmtcmd_base)==16,"command list ABI");
static Object *render_resource(PCJitFreeMetalBridge *b,uint64_t handle,uint32_t kind,uint64_t device) {
    Object *o=by_handle(b,handle);
    return o && o->kind==kind && (o->references || o->internal_references) && o->device_identity==device ? o : NULL;
}
static int render_range(const PCJitFreeMetalGuestMemory *m,uint64_t a,size_t n,unsigned mode) {
    return a && a<=UINT64_MAX-n && m->access(m->context,a,n,mode);
}
static int render_attachment(PCJitFreeMetalBridge *b,uint64_t *handle,uint32_t level,uint32_t slice,uint32_t plane,
    uint64_t device,uint32_t *width,uint32_t *height,uint32_t *samples) {
    Object *o=render_resource(b,*handle,TEXTURE,device);if(!o)return 0;
    PCJitFreeMetalTextureInfo *t=&o->texture_info;
    uint32_t type=t->layout&255,mips=(t->layout>>8)&255,count=(t->layout>>16)&255;
    if(level>=mips || !(t->layout>>24&4) || plane || (type!=2 && type!=3 && type!=4))return 0;
    if(slice>=t->array_length)return 0;
    uint32_t w=t->width>>level,h=t->height>>level;if(!w)w=1;if(!h)h=1;
    *width=w;*height=h;*samples=count;*handle=o->native;return 1;
}
// Metal constrains rendering to the smallest attached dimensions. Different
// attachment sizes are legal; their raster sample counts must still agree.
static int render_target_extent(uint32_t w,uint32_t h,uint32_t count,
    uint32_t *width,uint32_t *height,uint32_t *samples) {
    if(*width) {
        if(count!=*samples)return 0;
        if(w<*width)*width=w;
        if(h<*height)*height=h;
    } else { *width=w;*height=h;*samples=count; }
    return 1;
}
// Investigation only: preserve the original scalar descriptor facts before
// replacing guest capabilities with native objects. Never print either kind
// of pointer. One failure record per stage per owning process bridge.
static void trace_render_pass_failure(PCJitFreeMetalBridge *b,unsigned stage,uint32_t status,
    const Object *command,const PCJitFreeMetalRenderPassInfo *original) {
#if defined(PC_JF_METAL_DIAGNOSTIC_TRACE) || defined(PC_JSNOW_NATIVE_MAIN)
    if(stage>=32)return;
    uint32_t bit=UINT32_C(1)<<stage;
    if(b->render_pass_failure_stages_logged&bit)return;
    b->render_pass_failure_stages_logged|=bit;
    fprintf(stderr,"[native-render-pass-failure] stage=%u status=%08x commandState=%u width=%u height=%u samples=%u arrays=%u visibility=%u\n",
        stage,status,command ? command->render_state : 0,
        original ? original->render_target_width : 0,original ? original->render_target_height : 0,
        original ? original->default_raster_sample_count : 0,original ? original->render_target_array_length : 0,
        original && original->visibility_buffer ? 1U : 0U);
    if(!original)return;
    for(unsigned i=0;i<10;i++) {
        uint64_t handle=0,resolve=0;uint32_t level=0,slice=0,plane=0,load=0,store=0;
        uint32_t resolve_level=0,resolve_slice=0,resolve_plane=0;
        if(i<8) {
            const PCJitFreeMetalColorAttachmentInfo *c=&original->colors[i];
            handle=c->texture;resolve=c->resolve_texture;level=c->level;slice=c->slice;plane=c->depth_plane;
            load=c->load_action;store=c->store_action;resolve_level=c->resolve_level;
            resolve_slice=c->resolve_slice;resolve_plane=c->resolve_depth_plane;
        } else if(i==8) {
            handle=original->depth.texture;level=original->depth.level;slice=original->depth.slice;
            plane=original->depth.depth_plane;load=original->depth.load_action;store=original->depth.store_action;
        } else {
            handle=original->stencil.texture;level=original->stencil.level;slice=original->stencil.slice;
            plane=original->stencil.depth_plane;load=original->stencil.load_action;store=original->stencil.store_action;
        }
        if(!handle && !resolve)continue;
        const Object *o=by_handle(b,handle),*r=by_handle(b,resolve);
        const PCJitFreeMetalTextureInfo empty={0};
        const PCJitFreeMetalTextureInfo *t=o && o->kind==TEXTURE ? &o->texture_info : &empty;
        const PCJitFreeMetalTextureInfo *rt=r && r->kind==TEXTURE ? &r->texture_info : &empty;
        fprintf(stderr,"[native-render-attachment] stage=%u slot=%u kind=%u owned=%u sameDevice=%u format=%u width=%u height=%u type=%u mips=%u samples=%u arrays=%u usage=%u level=%u slice=%u plane=%u load=%u store=%u resolveKind=%u resolveWidth=%u resolveHeight=%u resolveSamples=%u resolveLevel=%u resolveSlice=%u resolvePlane=%u\n",
            stage,i,o ? o->kind : 0,o && (o->references || o->internal_references) ? 1U : 0U,
            o && command && o->device_identity==command->device_identity ? 1U : 0U,
            t->pixel_format,t->width,t->height,t->layout&255,(t->layout>>8)&255,(t->layout>>16)&255,
            t->array_length,t->layout>>24,level,slice,plane,load,store,r ? r->kind : 0,
            rt->width,rt->height,(rt->layout>>16)&255,resolve_level,resolve_slice,resolve_plane);
    }
#else
    (void)b;(void)stage;(void)status;(void)command;(void)original;
#endif
}
static int32_t game_render_pass(PCJitFreeMetalBridge *b,uint64_t address,
    const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    uint64_t a[3];if(!render_range(m,address,24,1) || !render_range(m,address+16,8,2)) { *status=ACCESS_VIOLATION;return 0; }
    int32_t e=m->read(m->context,address,a,24);if(e)return e;
    Object *command=render_resource(b,a[0],COMMAND_BUFFER,by_handle(b,a[0]) ? by_handle(b,a[0])->device_identity : 0);
    if(!command) { *status=INVALID_HANDLE;return 0; }
    if(command->commit_state || command->render_state==1 || command->render_state==3) {
        *status=INVALID_PARAMETER;trace_render_pass_failure(b,1,*status,command,NULL);return 0;
    }
    PCJitFreeMetalRenderPassInfo pass;
    if(!render_range(m,a[1],sizeof(pass),1)) { *status=ACCESS_VIOLATION;return 0; }
    e=m->read(m->context,a[1],&pass,sizeof(pass));if(e)return e;
    const PCJitFreeMetalRenderPassInfo *diagnostic=&pass;
#if defined(PC_JF_METAL_DIAGNOSTIC_TRACE) || defined(PC_JSNOW_NATIVE_MAIN)
    const PCJitFreeMetalRenderPassInfo original=pass;diagnostic=&original;
#endif
#define RENDER_REJECT(stage,value) do { *status=(value);trace_render_pass_failure(b,(stage),*status,command,diagnostic);return 0; } while(0)
    uint32_t width=0,height=0,samples=0;
    if(pass.render_target_array_length>1 || pass.visibility_buffer) { RENDER_REJECT(2,NOT_IMPLEMENTED); }
    for(unsigned i=0;i<8;i++) {
        PCJitFreeMetalColorAttachmentInfo *c=&pass.colors[i];
        if(!c->texture) { memset(c,0,sizeof(*c));continue; }
        if(c->load_action>WMTLoadActionClear || c->store_action>WMTStoreActionUnknown) {
            RENDER_REJECT(3,INVALID_PARAMETER);
        }
        // Unknown is deferred store selection, not a resolve action. The
        // supported command subset cannot select it before endEncoding.
        if(c->store_action==WMTStoreActionUnknown) { RENDER_REJECT(4,NOT_IMPLEMENTED); }
        uint32_t cw=0,ch=0,cs=0;
        if(!render_attachment(b,&c->texture,c->level,c->slice,c->depth_plane,command->device_identity,&cw,&ch,&cs) ||
           !render_target_extent(cw,ch,cs,&width,&height,&samples)) {
            RENDER_REJECT(5,INVALID_PARAMETER);
        }
        for(unsigned j=0;j<4;j++)if(!isfinite(c->clear_color[j])) { RENDER_REJECT(6,INVALID_PARAMETER); }
        if(c->resolve_texture) {
            uint32_t rw=0,rh=0,rs=0;
            if(!render_attachment(b,&c->resolve_texture,c->resolve_level,c->resolve_slice,c->resolve_depth_plane,
               command->device_identity,&rw,&rh,&rs) || rs!=1 || cs==1 || rw!=cw || rh!=ch ||
               (c->store_action!=WMTStoreActionMultisampleResolve &&
                c->store_action!=WMTStoreActionStoreAndMultisampleResolve)) { RENDER_REJECT(7,INVALID_PARAMETER); }
        } else if(c->store_action==WMTStoreActionMultisampleResolve ||
                  c->store_action==WMTStoreActionStoreAndMultisampleResolve) { RENDER_REJECT(8,INVALID_PARAMETER); }
    }
    if(pass.depth.texture) {
        uint32_t dw=0,dh=0,ds=0;
        if(pass.depth.load_action>2 || pass.depth.store_action>1 || !isfinite(pass.depth.clear_depth) ||
           pass.depth.clear_depth<0 || pass.depth.clear_depth>1 ||
           !render_attachment(b,&pass.depth.texture,pass.depth.level,pass.depth.slice,pass.depth.depth_plane,
               command->device_identity,&dw,&dh,&ds) ||
           !render_target_extent(dw,dh,ds,&width,&height,&samples)) { RENDER_REJECT(9,INVALID_PARAMETER); }
        pass.depth.padding=0;
    } else memset(&pass.depth,0,sizeof(pass.depth));
    if(pass.stencil.texture) {
        uint32_t sw=0,sh=0,ss=0;
        if(pass.stencil.load_action>2 || pass.stencil.store_action>1 ||
           !render_attachment(b,&pass.stencil.texture,pass.stencil.level,pass.stencil.slice,pass.stencil.depth_plane,
               command->device_identity,&sw,&sh,&ss) ||
           !render_target_extent(sw,sh,ss,&width,&height,&samples)) { RENDER_REJECT(10,INVALID_PARAMETER); }
        memset(pass.stencil.padding,0,sizeof(pass.stencil.padding));
    } else memset(&pass.stencil,0,sizeof(pass.stencil));
    if(!width || pass.render_target_width>width || pass.render_target_height>height) { RENDER_REJECT(11,INVALID_PARAMETER); }
    pass.padding=0;pass.padding2=0;
    Object *slot=free_object(b);if(!slot) { *status=INSUFFICIENT_RESOURCES;return 0; }
    *status=retain_dependency(b,command);if(*status)return 0;
    uint64_t parent=command->handle,n[3]={command->native,(uint64_t)(uintptr_t)&pass,0};
    command->render_state=3;*status=native_call(b,32,n,24);
    if(*status || !n[2]) {
        if(!*status)*status=UNSUCCESSFUL;trace_render_pass_failure(b,12,*status,command,diagnostic);
        (void)release_dependency(b,&parent);return 0;
    }
    Object *encoder=NULL;*status=register_factory_result(b,slot,n[2],RENDER_ENCODER,&encoder);
    if(*status) { (void)release_dependency(b,&parent);return 0; }
    encoder->parent_handle=parent;encoder->render_state=1;encoder->device_identity=command->device_identity;
    encoder->width=pass.render_target_width ? pass.render_target_width : width;
    encoder->height=pass.render_target_height ? pass.render_target_height : height;
    encoder->count=samples;command->render_state=1;
    b->stats.render_encoder_calls++;
    e=m->write(m->context,address+16,&encoder->handle,8);
    if(e) { (void)end_render_encoder(b,encoder,1);command->render_state=3;rollback_immutable_result(b,encoder); }
    else presentation_pool_lease(b,encoder);
#undef RENDER_REJECT
    return e;
}
// Bound a full batch and resolve it atomically before any command reaches Metal.
// Buffer-offset updates use binding state retained from prior valid batches.
typedef struct { uint8_t bytes[80];void *side; } RenderNode;
static size_t render_command_bytes(uint16_t op) {
    switch(op) {
    case 0:return sizeof(struct wmtcmd_render_nop);
    case 1:return sizeof(struct wmtcmd_render_useresource);
    case 2:case 4:return sizeof(struct wmtcmd_render_setbuffer);
    case 3:case 5:return sizeof(struct wmtcmd_render_setbufferoffset);
    case 10:return sizeof(struct wmtcmd_render_settexture);
    case 11:return sizeof(struct wmtcmd_render_setbytes);
    case 12:return sizeof(struct wmtcmd_render_setrasterizerstate);
    case 13:return sizeof(struct wmtcmd_render_setviewports);
    case 14:return sizeof(struct wmtcmd_render_setscissorrects);
    case 15:return sizeof(struct wmtcmd_render_setpso);
    case 16:return sizeof(struct wmtcmd_render_setdsso);
    case 17:return sizeof(struct wmtcmd_render_setblendcolor);
    case 19:return sizeof(struct wmtcmd_render_draw);
    case 20:return sizeof(struct wmtcmd_render_draw_indexed);
    case 21:return sizeof(struct wmtcmd_render_draw_indirect);
    case 22:return sizeof(struct wmtcmd_render_draw_indexed_indirect);
    case 35:return sizeof(struct wmtcmd_render_setviewport);
    case 36:return sizeof(struct wmtcmd_render_setscissorrect);
    default:return 0;
    }
}
static int render_viewport_valid(const struct WMTViewport *p) {
    return isfinite(p->originX) && isfinite(p->originY) && isfinite(p->width) && isfinite(p->height) &&
        isfinite(p->znear) && isfinite(p->zfar) && p->width>=0 && p->height>=0 && p->width<=32768 && p->height<=32768 &&
        p->originX>=-32768 && p->originX<=32768 && p->originY>=-32768 && p->originY<=32768 &&
        p->znear>=0 && p->znear<=1 && p->zfar>=0 && p->zfar<=1;
}
static int render_scissor_valid(const struct WMTScissorRect *s,const Object *encoder) {
    return s->x<=encoder->width && s->y<=encoder->height && s->width<=encoder->width-s->x && s->height<=encoder->height-s->y;
}
static int render_buffer_range(PCJitFreeMetalBridge *b,uint64_t *handle,uint64_t offset,uint64_t bytes,uint64_t device) {
    Object *o=render_resource(b,*handle,BUFFER,device);
    if(!o || offset>o->buffer_length || bytes>o->buffer_length-offset)return 0;
    *handle=o->native;return 1;
}
static int32_t game_render_commands(PCJitFreeMetalBridge *b,uint64_t address,
    const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    uint64_t a[2];if(!render_range(m,address,16,1)) { *status=ACCESS_VIOLATION;return 0; }
    int32_t e=m->read(m->context,address,a,16);if(e)return e;
    Object *encoder=by_handle(b,a[0]);
    if(!encoder || encoder->kind!=RENDER_ENCODER || (!encoder->references && !encoder->internal_references)) { *status=INVALID_HANDLE;return 0; }
    if(encoder->render_state!=1) { *status=INVALID_PARAMETER;return 0; }
    enum { MAX_NODES=1024 };
    RenderNode *nodes=calloc(MAX_NODES,sizeof(*nodes));uint64_t *seen=calloc(MAX_NODES,8);
    if(!nodes || !seen) { free(nodes);free(seen);*status=INSUFFICIENT_RESOURCES;return 0; }
    uint64_t bindings[2][31];memcpy(bindings,encoder->render_bindings,sizeof(bindings));
    uint32_t has_pipeline=encoder->has_pipeline;uint64_t at=a[1];unsigned count=0;size_t side_total=0;
    *status=SUCCESS;
    while(at && !*status && !e) {
        if(count==MAX_NODES) { *status=INSUFFICIENT_RESOURCES;break; }
        unsigned i=0;for(;i<count;i++)if(seen[i]==at)break;
        if(i<count) { *status=INVALID_PARAMETER;break; }
        uint16_t op=0;if(!render_range(m,at,16,1)) { *status=ACCESS_VIOLATION;break; }
        e=m->read(m->context,at,&op,2);if(e)break;
        size_t bytes=render_command_bytes(op);
        if(!bytes || bytes>sizeof(nodes[count].bytes)) { *status=NOT_IMPLEMENTED;break; }
        if(!render_range(m,at,bytes,1)) { *status=ACCESS_VIOLATION;break; }
        RenderNode *node=&nodes[count];e=m->read(m->context,at,node->bytes,bytes);if(e)break;
        struct wmtcmd_base *head=(void *)node->bytes;
        seen[count]=at;at=(uint64_t)(uintptr_t)head->next.ptr;head->next.ptr=NULL;
        memset(node->bytes+2,0,6);
        if(count)((struct wmtcmd_base *)(void *)nodes[count-1].bytes)->next.ptr=head;
        count++;
        if(op==1) {
            struct wmtcmd_render_useresource *c=(void *)node->bytes;Object *r=by_handle(b,c->resource);
            if(!r || (r->kind!=TEXTURE && r->kind!=BUFFER) || (!r->references && !r->internal_references) ||
               r->device_identity!=encoder->device_identity || !c->usage || (c->usage&~7) || !c->stages || (c->stages&~3)) *status=INVALID_PARAMETER;
            else c->resource=r->native;
        } else if(op==2 || op==4) {
            struct wmtcmd_render_setbuffer *c=(void *)node->bytes;unsigned stage=op==4;
            if(c->index>=31 || (!c->buffer && c->offset)) { *status=INVALID_PARAMETER;continue; }
            bindings[stage][c->index]=c->buffer;
            if(c->buffer && !render_buffer_range(b,&c->buffer,c->offset,0,encoder->device_identity))*status=INVALID_HANDLE;
        } else if(op==3 || op==5) {
            struct wmtcmd_render_setbufferoffset *c=(void *)node->bytes;unsigned stage=op==5;
            if(c->index>=31) { *status=INVALID_PARAMETER;continue; }
            uint64_t h=bindings[stage][c->index];
            if(!render_buffer_range(b,&h,c->offset,0,encoder->device_identity))*status=INVALID_HANDLE;
        } else if(op==10) {
            struct wmtcmd_render_settexture *c=(void *)node->bytes;
            if(c->index>=128) { *status=INVALID_PARAMETER;continue; }
            if(c->texture) { Object *o=render_resource(b,c->texture,TEXTURE,encoder->device_identity);
                if(!o)*status=INVALID_HANDLE;else c->texture=o->native; }
        } else if(op==11 || op==13 || op==14) {
            uint64_t *pointer=(void *)(node->bytes+16);size_t length=0;unsigned n=0;
            if(op==11) { struct wmtcmd_render_setbytes *c=(void *)node->bytes;
                if(c->index>=31 || !c->length || c->length>4096) { *status=INVALID_PARAMETER;continue; }
                length=(size_t)c->length;bindings[1][c->index]=0;
            } else { n=node->bytes[24];if(!n || n>16) { *status=INVALID_PARAMETER;continue; }
                length=n*(op==13 ? sizeof(struct WMTViewport) : sizeof(struct WMTScissorRect)); }
            if(!render_range(m,*pointer,length,1)) { *status=ACCESS_VIOLATION;continue; }
            if(side_total+length>1024*1024) { *status=INSUFFICIENT_RESOURCES;continue; }
            node->side=malloc(length);if(!node->side) { *status=INSUFFICIENT_RESOURCES;continue; }
            side_total+=length;e=m->read(m->context,*pointer,node->side,length);if(e)continue;
            *pointer=(uint64_t)(uintptr_t)node->side;
            for(unsigned j=0;j<n;j++)if(op==13 ? !render_viewport_valid((struct WMTViewport *)node->side+j) :
                !render_scissor_valid((struct WMTScissorRect *)node->side+j,encoder))*status=INVALID_PARAMETER;
        } else if(op==12) {
            struct wmtcmd_render_setrasterizerstate *c=(void *)node->bytes;
            if(c->fill_mode>1 || c->cull_mode>2 || c->depth_clip_mode>1 || c->winding>1 ||
               !isfinite(c->depth_bias) || !isfinite(c->scole_scale) || !isfinite(c->depth_bias_clamp))*status=INVALID_PARAMETER;
        } else if(op==15 || op==16) {
            uint64_t *h=(void *)(node->bytes+16);
            if(!*h && op==16)continue;
            Object *o=render_resource(b,*h,op==15 ? RENDER_PIPELINE : DEPTH_STENCIL,encoder->device_identity);
            if(!o)*status=INVALID_HANDLE;else { *h=o->native;if(op==15)has_pipeline=1; }
        } else if(op==17) {
            float color[4];memcpy(color,node->bytes+16,16);for(unsigned j=0;j<4;j++)if(!isfinite(color[j]))*status=INVALID_PARAMETER;
        } else if(op>=19 && op<=22) {
            if(!has_pipeline || node->bytes[16]>4) { *status=INVALID_PARAMETER;continue; }
            if(op==19) { struct wmtcmd_render_draw *c=(void *)node->bytes;
                if(c->vertex_start>UINT32_MAX || c->vertex_count>UINT32_MAX-c->vertex_start || c->instance_count>1048576)*status=INVALID_PARAMETER;
            } else if(op==20) { struct wmtcmd_render_draw_indexed *c=(void *)node->bytes;
                if(c->index_type>1 || c->index_count>UINT32_MAX || c->instance_count>1048576 ||
                   (c->index_buffer_offset&((2U<<c->index_type)-1)) ||
                   !render_buffer_range(b,&c->index_buffer,c->index_buffer_offset,c->index_count*(2U<<c->index_type),encoder->device_identity))*status=INVALID_PARAMETER;
            } else if(op==21) { struct wmtcmd_render_draw_indirect *c=(void *)node->bytes;
                if((c->indirect_args_offset&3) || !render_buffer_range(b,&c->indirect_args_buffer,c->indirect_args_offset,16,encoder->device_identity))*status=INVALID_PARAMETER;
            } else { struct wmtcmd_render_draw_indexed_indirect *c=(void *)node->bytes;
                if(c->index_type>1 || (c->index_buffer_offset&((2U<<c->index_type)-1)) || (c->indirect_args_offset&3) ||
                   !render_buffer_range(b,&c->index_buffer,c->index_buffer_offset,0,encoder->device_identity) ||
                   !render_buffer_range(b,&c->indirect_args_buffer,c->indirect_args_offset,20,encoder->device_identity))*status=INVALID_PARAMETER;
            }
        } else if(op==35) { if(!render_viewport_valid(&((struct wmtcmd_render_setviewport *)(void *)node->bytes)->viewport))*status=INVALID_PARAMETER;
        } else if(op==36) { if(!render_scissor_valid(&((struct wmtcmd_render_setscissorrect *)(void *)node->bytes)->scissor_rect,encoder))*status=INVALID_PARAMETER; }
    }
    if(!e && !*status && count) {
        uint64_t n[2]={encoder->native,(uint64_t)(uintptr_t)nodes[0].bytes};
        *status=native_call(b,38,n,16);
        if(!*status) { memcpy(encoder->render_bindings,bindings,sizeof(bindings));encoder->has_pipeline=has_pipeline;b->stats.render_command_batches++; }
        else encoder->render_state=3;
    }
    for(unsigned i=0;i<count;i++)free(nodes[i].side);
    free(nodes);free(seen);return e;
}
