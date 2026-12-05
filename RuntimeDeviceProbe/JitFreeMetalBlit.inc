// SPDX-License-Identifier: GPL-2.0-or-later
// Pinned DXMT copies run on the GPU. Resolve only this process's owned
// resources, and validate an entire command batch before native submission.
static int32_t game_blit_encoder(PCJitFreeMetalBridge *b,uint64_t address,
    const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    uint64_t a[2];if(!render_range(m,address,16,1) || !render_range(m,address+8,8,2)) { *status=ACCESS_VIOLATION;return 0; }
    int32_t e=m->read(m->context,address,a,16);if(e)return e;
    Object *command=by_handle(b,a[0]);
    if(!command || command->kind!=COMMAND_BUFFER || (!command->references && !command->internal_references)) { *status=INVALID_HANDLE;return 0; }
    if(command->commit_state || command->render_state==1 || command->render_state==3) { *status=INVALID_PARAMETER;return 0; }
    Object *slot=free_object(b);if(!slot) { *status=INSUFFICIENT_RESOURCES;return 0; }
    *status=retain_dependency(b,command);if(*status)return 0;
    uint64_t parent=command->handle,n[2]={command->native,0};command->render_state=3;
    *status=native_call(b,30,n,16);
    if(*status || !n[1]) { if(!*status)*status=UNSUCCESSFUL;(void)release_dependency(b,&parent);return 0; }
    Object *encoder=NULL;*status=register_factory_result(b,slot,n[1],BLIT_ENCODER,&encoder);
    if(*status) { (void)release_dependency(b,&parent);return 0; }
    encoder->parent_handle=parent;encoder->render_state=1;encoder->device_identity=command->device_identity;
    command->render_state=1;b->stats.blit_encoder_calls++;
    e=m->write(m->context,address+8,&encoder->handle,8);
    if(e) { (void)end_render_encoder(b,encoder,1);command->render_state=3;rollback_immutable_result(b,encoder); }
    else presentation_pool_lease(b,encoder);
    return e;
}
static Object *blit_texture_region(PCJitFreeMetalBridge *b,uint64_t handle,uint32_t slice,uint32_t level,
    struct WMTOrigin origin,struct WMTSize size,uint64_t device) {
    Object *o=render_resource(b,handle,TEXTURE,device);if(!o)return NULL;
    PCJitFreeMetalTextureInfo *t=&o->texture_info;
    unsigned type=t->layout&255,mips=t->layout>>8&255,samples=t->layout>>16&255;
    if(samples!=1 || level>=mips || !size.width || !size.height || !size.depth)return NULL;
    uint64_t w=t->width>>level,h=t->height>>level,d=t->depth>>level;
    if(!w)w=1;if(!h)h=1;if(!d)d=1;
    if(slice>=t->array_length*((type==5 || type==6) ? 6U : 1U) ||
       origin.x>w || size.width>w-origin.x || origin.y>h || size.height>h-origin.y ||
       origin.z>d || size.depth>d-origin.z)return NULL;
    unsigned fmt=t->pixel_format&1023;
    if(fmt>=130 && fmt<=153 && ((origin.x&3) || (origin.y&3) ||
       ((size.width&3) && origin.x+size.width!=w) || ((size.height&3) && origin.y+size.height!=h)))return NULL;
    return o;
}
static int blit_buffer_footprint(const Object *texture,struct WMTSize size,uint64_t offset,
    uint32_t row,uint32_t image,uint64_t *bytes) {
    PCJitFreeMetalTextureInfo t=texture->texture_info;unsigned fmt=t.pixel_format&1023;
    unsigned block=(fmt>=130 && fmt<=153) ? 4 : 1;
    // Packed depth/stencil extraction needs option-specific layouts. Keep it
    // unsupported until both aspects have an independently checked ABI.
    if(fmt==255 || fmt==260 || fmt==261 || fmt==262)return 0;
    t.width=t.height=t.depth=t.array_length=1;t.layout=0x01010102;t.reserved=t.mach_port=0;t.gpu_resource_id=0;
    uint64_t unit=pc_jf_metal_texture_payload_bytes(&t);
    if(!unit || offset%unit)return 0;
    uint64_t tight=((size.width+block-1)/block)*unit,rows=(size.height+block-1)/block;
    if(row<tight || row%unit)return 0;
    uint64_t plane=(rows-1)*row+tight;
    if(size.depth>1 && (image<rows*row || image%unit))return 0;
    *bytes=(size.depth-1)*image+plane;return 1;
}
typedef struct { uint64_t words[18]; } BlitNode;
static size_t blit_command_bytes(uint16_t op) {
    switch(op) {
    case 0:return sizeof(struct wmtcmd_blit_nop);
    case 1:return sizeof(struct wmtcmd_blit_copy_from_buffer_to_buffer);
    case 2:return sizeof(struct wmtcmd_blit_copy_from_buffer_to_texture);
    case 3:return sizeof(struct wmtcmd_blit_copy_from_texture_to_buffer);
    case 4:return sizeof(struct wmtcmd_blit_copy_from_texture_to_texture);
    case 5:return sizeof(struct wmtcmd_blit_generate_mipmaps);
    case 8:return sizeof(struct wmtcmd_blit_fillbuffer);
    default:return 0;
    }
}
static int32_t game_blit_commands(PCJitFreeMetalBridge *b,uint64_t address,
    const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    uint64_t a[2];if(!render_range(m,address,16,1)) { *status=ACCESS_VIOLATION;return 0; }
    int32_t e=m->read(m->context,address,a,16);if(e)return e;
    Object *encoder=by_handle(b,a[0]);
    if(!encoder || encoder->kind!=BLIT_ENCODER || (!encoder->references && !encoder->internal_references)) { *status=INVALID_HANDLE;return 0; }
    if(encoder->render_state!=1) { *status=INVALID_PARAMETER;return 0; }
    enum { MAX_BLITS=1024 };BlitNode *nodes=calloc(MAX_BLITS,sizeof(*nodes));uint64_t *seen=calloc(MAX_BLITS,8);
    if(!nodes || !seen) { free(nodes);free(seen);*status=INSUFFICIENT_RESOURCES;return 0; }
    uint64_t at=a[1],device=encoder->device_identity;unsigned count=0;*status=SUCCESS;
    while(at && !e && !*status) {
        if(count==MAX_BLITS) { *status=INSUFFICIENT_RESOURCES;break; }
        unsigned i=0;for(;i<count;i++)if(seen[i]==at)break;
        if(i<count) { *status=INVALID_PARAMETER;break; }
        uint16_t op=0;if(!render_range(m,at,16,1)) { *status=ACCESS_VIOLATION;break; }
        e=m->read(m->context,at,&op,2);if(e)break;
        size_t bytes=blit_command_bytes(op);
        if(!bytes || bytes>sizeof(*nodes)) { *status=NOT_IMPLEMENTED;break; }
        if(!render_range(m,at,bytes,1)) { *status=ACCESS_VIOLATION;break; }
        e=m->read(m->context,at,&nodes[count],bytes);if(e)break;
        struct wmtcmd_base *head=(void *)&nodes[count];seen[count]=at;at=(uint64_t)(uintptr_t)head->next.ptr;
        head->next.ptr=NULL;memset(head->reserved,0,sizeof(head->reserved));
        if(count)((struct wmtcmd_base *)(void *)&nodes[count-1])->next.ptr=head;
        count++;
        if(op==1) {
            struct wmtcmd_blit_copy_from_buffer_to_buffer *c=(void *)head;uint64_t src=c->src,dst=c->dst;
            if(((c->src_offset|c->dst_offset|c->copy_length)&3) ||
               !render_buffer_range(b,&c->src,c->src_offset,c->copy_length,device) ||
               !render_buffer_range(b,&c->dst,c->dst_offset,c->copy_length,device) ||
               (src==dst && c->copy_length && c->src_offset<c->dst_offset+c->copy_length && c->dst_offset<c->src_offset+c->copy_length))
                *status=INVALID_PARAMETER;
        } else if(op==2) {
            struct wmtcmd_blit_copy_from_buffer_to_texture *c=(void *)head;
            Object *texture=blit_texture_region(b,c->dst,c->slice,c->level,c->origin,c->size,device);uint64_t length=0;
            if(!texture || !blit_buffer_footprint(texture,c->size,c->src_offset,c->bytes_per_row,c->bytes_per_image,&length) ||
               !render_buffer_range(b,&c->src,c->src_offset,length,device))*status=INVALID_PARAMETER;
            else c->dst=texture->native;
        } else if(op==3) {
            struct wmtcmd_blit_copy_from_texture_to_buffer *c=(void *)head;
            Object *texture=blit_texture_region(b,c->src,c->slice,c->level,c->origin,c->size,device);uint64_t length=0;
            if(c->options || !texture || !blit_buffer_footprint(texture,c->size,c->offset,c->bytes_per_row,c->bytes_per_image,&length) ||
               !render_buffer_range(b,&c->dst,c->offset,length,device))*status=INVALID_PARAMETER;
            else { c->src=texture->native;c->reserved2=0; }
        } else if(op==4) {
            struct wmtcmd_blit_copy_from_texture_to_texture *c=(void *)head;
            Object *src=blit_texture_region(b,c->src,c->src_slice,c->src_level,c->src_origin,c->src_size,device),
                   *dst=blit_texture_region(b,c->dst,c->dst_slice,c->dst_level,c->dst_origin,c->src_size,device);
            if(!src || !dst || src==dst || src->texture_info.pixel_format!=dst->texture_info.pixel_format)*status=INVALID_PARAMETER;
            else { c->src=src->native;c->dst=dst->native; }
        } else if(op==5) {
            struct wmtcmd_blit_generate_mipmaps *c=(void *)head;Object *t=render_resource(b,c->texture,TEXTURE,device);
            // Only the common filterable color formats are qualified here.
            if(!t || (t->texture_info.layout>>8&255)<2 || (t->texture_info.layout>>16&255)!=1)*status=INVALID_PARAMETER;
            else { unsigned fmt=t->texture_info.pixel_format&1023;
                if(fmt!=10 && fmt!=30 && fmt!=70 && fmt!=71 && fmt!=80 && fmt!=81 && fmt!=115)*status=NOT_IMPLEMENTED;
                else c->texture=t->native; }
        } else if(op==8) {
            struct wmtcmd_blit_fillbuffer *c=(void *)head;
            if(((c->offset|c->length)&3) || !render_buffer_range(b,&c->buffer,c->offset,c->length,device))*status=INVALID_PARAMETER;
        }
    }
    if(!e && !*status && count) {
        Object *command=by_handle(b,encoder->parent_handle);
        if(!command){*status=INVALID_HANDLE;free(nodes);free(seen);return 0;}
        for(unsigned i=0;i<count && !*status;i++) {
            struct wmtcmd_base *head=(void *)&nodes[i];Object *buffer=NULL,*texture=NULL;uint64_t offset=0,length=0;
            if(head->type==1){struct wmtcmd_blit_copy_from_buffer_to_buffer *c=(void *)head;buffer=by_native(b,c->dst);offset=c->dst_offset;length=c->copy_length;}
            else if(head->type==3){struct wmtcmd_blit_copy_from_texture_to_buffer *c=(void *)head;buffer=by_native(b,c->dst);offset=c->offset;texture=by_native(b,c->src);if(!texture || !blit_buffer_footprint(texture,c->size,c->offset,c->bytes_per_row,c->bytes_per_image,&length)){*status=INVALID_PARAMETER;break;}}
            else if(head->type==8){struct wmtcmd_blit_fillbuffer *c=(void *)head;buffer=by_native(b,c->buffer);offset=c->offset;length=c->length;}
            else if(head->type==2)texture=by_native(b,((struct wmtcmd_blit_copy_from_buffer_to_texture *)(void *)head)->dst);
            else if(head->type==4)texture=by_native(b,((struct wmtcmd_blit_copy_from_texture_to_texture *)(void *)head)->dst);
            if(!buffer && texture && texture->parent_handle){buffer=by_handle(b,texture->parent_handle);if(buffer && buffer->kind==BUFFER){offset=0;length=buffer->buffer_length;}}
            if(buffer && buffer->kind==BUFFER)*status=mark_buffer_writeback(b,command,buffer,offset,length);
        }
        if(*status){free(nodes);free(seen);return 0;}
        uint64_t n[2]={encoder->native,(uint64_t)(uintptr_t)nodes};*status=native_call(b,36,n,16);
        if(!*status)b->stats.blit_command_batches++;else encoder->render_state=3;
    }
    free(nodes);free(seen);return e;
}
