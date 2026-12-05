// SPDX-License-Identifier: GPL-2.0-or-later
// Public Metal command encoding, adapted from the pinned DXMT winemetal ABI.
// The common bridge has copied every node and resolved all resource handles.
static int32_t render_commands(uint64_t object, struct wmtcmd_base *next) {
    id<MTLRenderCommandEncoder> encoder=(id<MTLRenderCommandEncoder>)(uintptr_t)object;
    while(next) {
        switch((enum WMTRenderCommandType)next->type) {
        default:return (int32_t)0xc0000002;
    case WMTRenderCommandNop:
      break;
    case WMTRenderCommandUseResource: {
      struct wmtcmd_render_useresource *body = (struct wmtcmd_render_useresource *)next;
      [encoder useResource:(id<MTLResource>)body->resource
                     usage:(MTLResourceUsage)body->usage
                    stages:(MTLRenderStages)body->stages];
      break;
    }
    case WMTRenderCommandSetVertexBuffer: {
      struct wmtcmd_render_setbuffer *body = (struct wmtcmd_render_setbuffer *)next;
      [encoder setVertexBuffer:(id<MTLBuffer>)body->buffer offset:body->offset atIndex:body->index];
      break;
    }
    case WMTRenderCommandSetVertexBufferOffset: {
      struct wmtcmd_render_setbufferoffset *body = (struct wmtcmd_render_setbufferoffset *)next;
      [encoder setVertexBufferOffset:body->offset atIndex:body->index];
      break;
    }
    case WMTRenderCommandSetFragmentBuffer: {
      struct wmtcmd_render_setbuffer *body = (struct wmtcmd_render_setbuffer *)next;
      [encoder setFragmentBuffer:(id<MTLBuffer>)body->buffer offset:body->offset atIndex:body->index];
      break;
    }
    case WMTRenderCommandSetFragmentBufferOffset: {
      struct wmtcmd_render_setbufferoffset *body = (struct wmtcmd_render_setbufferoffset *)next;
      [encoder setFragmentBufferOffset:body->offset atIndex:body->index];
      break;
    }
    case WMTRenderCommandSetFragmentBytes: {
      struct wmtcmd_render_setbytes *body = (struct wmtcmd_render_setbytes *)next;
      [encoder setFragmentBytes:body->bytes.ptr length:body->length atIndex:body->index];
      break;
    }
    case WMTRenderCommandSetFragmentTexture: {
      struct wmtcmd_render_settexture *body = (struct wmtcmd_render_settexture *)next;
      [encoder setFragmentTexture:(id<MTLTexture>)body->texture atIndex:body->index];
      break;
    }
    case WMTRenderCommandSetRasterizerState: {
      struct wmtcmd_render_setrasterizerstate *body = (struct wmtcmd_render_setrasterizerstate *)next;
      [encoder setTriangleFillMode:(MTLTriangleFillMode)body->fill_mode];
      [encoder setCullMode:(MTLCullMode)body->cull_mode];
      [encoder setDepthClipMode:(MTLDepthClipMode)body->depth_clip_mode];
      [encoder setDepthBias:body->depth_bias slopeScale:body->scole_scale clamp:body->depth_bias_clamp];
      [encoder setFrontFacingWinding:(MTLWinding)body->winding];
      break;
    }
    case WMTRenderCommandSetViewports: {
      struct wmtcmd_render_setviewports *body = (struct wmtcmd_render_setviewports *)next;
      [encoder setViewports:(const MTLViewport *)body->viewports.ptr count:body->viewport_count];
      break;
    }
    case WMTRenderCommandSetScissorRects: {
      struct wmtcmd_render_setscissorrects *body = (struct wmtcmd_render_setscissorrects *)next;
      [encoder setScissorRects:(const MTLScissorRect *)body->scissor_rects.ptr count:body->rect_count];
      break;
    }
    case WMTRenderCommandSetPSO: {
      struct wmtcmd_render_setpso *body = (struct wmtcmd_render_setpso *)next;
      [encoder setRenderPipelineState:(id<MTLRenderPipelineState>)body->pso];
      break;
    }
    case WMTRenderCommandSetDSSO: {
      struct wmtcmd_render_setdsso *body = (struct wmtcmd_render_setdsso *)next;
      [encoder setDepthStencilState:(id<MTLDepthStencilState>)body->dsso];
      [encoder setStencilReferenceValue:body->stencil_ref];
      break;
    }
    case WMTRenderCommandSetBlendFactorAndStencilRef: {
      struct wmtcmd_render_setblendcolor *body = (struct wmtcmd_render_setblendcolor *)next;
      [encoder setBlendColorRed:body->red green:body->green blue:body->blue alpha:body->alpha];
      [encoder setStencilReferenceValue:body->stencil_ref];
      break;
    }
    case WMTRenderCommandDraw: {
      struct wmtcmd_render_draw *body = (struct wmtcmd_render_draw *)next;
      [encoder drawPrimitives:(MTLPrimitiveType)body->primitive_type
                  vertexStart:body->vertex_start
                  vertexCount:body->vertex_count
                instanceCount:body->instance_count
                 baseInstance:body->base_instance];
      break;
    }
    case WMTRenderCommandDrawIndexed: {
      struct wmtcmd_render_draw_indexed *body = (struct wmtcmd_render_draw_indexed *)next;
      [encoder drawIndexedPrimitives:(MTLPrimitiveType)body->primitive_type
                          indexCount:body->index_count
                           indexType:(MTLIndexType)body->index_type
                         indexBuffer:(id<MTLBuffer>)body->index_buffer
                   indexBufferOffset:body->index_buffer_offset
                       instanceCount:body->instance_count
                          baseVertex:body->base_vertex
                        baseInstance:body->base_instance];
      break;
    }
    case WMTRenderCommandDrawIndirect: {
      struct wmtcmd_render_draw_indirect *body = (struct wmtcmd_render_draw_indirect *)next;
      [encoder drawPrimitives:(MTLPrimitiveType)body->primitive_type
                indirectBuffer:(id<MTLBuffer>)body->indirect_args_buffer
          indirectBufferOffset:body->indirect_args_offset];
      break;
    }
    case WMTRenderCommandDrawIndexedIndirect: {
      struct wmtcmd_render_draw_indexed_indirect *body = (struct wmtcmd_render_draw_indexed_indirect *)next;
      [encoder drawIndexedPrimitives:(MTLPrimitiveType)body->primitive_type
                           indexType:(MTLIndexType)body->index_type
                         indexBuffer:(id<MTLBuffer>)body->index_buffer
                   indexBufferOffset:body->index_buffer_offset
                      indirectBuffer:(id<MTLBuffer>)body->indirect_args_buffer
                indirectBufferOffset:body->indirect_args_offset];
      break;
    }
    case WMTRenderCommandSetViewport: {
      struct wmtcmd_render_setviewport *body = (struct wmtcmd_render_setviewport *)next;
      union {
        struct WMTViewport src;
        MTLViewport dst;
      } u = {.src = body->viewport};
      [encoder setViewport:u.dst];
      break;
    }
    case WMTRenderCommandSetScissorRect: {
      struct wmtcmd_render_setscissorrect *body = (struct wmtcmd_render_setscissorrect *)next;
      union {
        struct WMTScissorRect src;
        MTLScissorRect dst;
      } u = {.src = body->scissor_rect};
      [encoder setScissorRect:u.dst];
      break;
    }
        }
        next=next->next.ptr;
    }
    return 0;
}
static int32_t blit_commands(uint64_t object, struct wmtcmd_base *next) {
    id<MTLBlitCommandEncoder> encoder=(id<MTLBlitCommandEncoder>)(uintptr_t)object;
    while(next) {
        switch(next->type) {
        case 0:break;
        case 1: {
            struct wmtcmd_blit_copy_from_buffer_to_buffer *c=(void *)next;
            [encoder copyFromBuffer:(id<MTLBuffer>)c->src sourceOffset:c->src_offset toBuffer:(id<MTLBuffer>)c->dst destinationOffset:c->dst_offset size:c->copy_length];break;
        }
        case 2: {
            struct wmtcmd_blit_copy_from_buffer_to_texture *c=(void *)next;
            [encoder copyFromBuffer:(id<MTLBuffer>)c->src sourceOffset:c->src_offset sourceBytesPerRow:c->bytes_per_row sourceBytesPerImage:c->bytes_per_image sourceSize:MTLSizeMake(c->size.width,c->size.height,c->size.depth) toTexture:(id<MTLTexture>)c->dst destinationSlice:c->slice destinationLevel:c->level destinationOrigin:MTLOriginMake(c->origin.x,c->origin.y,c->origin.z)];break;
        }
        case 3: {
            struct wmtcmd_blit_copy_from_texture_to_buffer *c=(void *)next;
            [encoder copyFromTexture:(id<MTLTexture>)c->src sourceSlice:c->slice sourceLevel:c->level sourceOrigin:MTLOriginMake(c->origin.x,c->origin.y,c->origin.z) sourceSize:MTLSizeMake(c->size.width,c->size.height,c->size.depth) toBuffer:(id<MTLBuffer>)c->dst destinationOffset:c->offset destinationBytesPerRow:c->bytes_per_row destinationBytesPerImage:c->bytes_per_image options:(MTLBlitOption)c->options];break;
        }
        case 4: {
            struct wmtcmd_blit_copy_from_texture_to_texture *c=(void *)next;
            [encoder copyFromTexture:(id<MTLTexture>)c->src sourceSlice:c->src_slice sourceLevel:c->src_level sourceOrigin:MTLOriginMake(c->src_origin.x,c->src_origin.y,c->src_origin.z) sourceSize:MTLSizeMake(c->src_size.width,c->src_size.height,c->src_size.depth) toTexture:(id<MTLTexture>)c->dst destinationSlice:c->dst_slice destinationLevel:c->dst_level destinationOrigin:MTLOriginMake(c->dst_origin.x,c->dst_origin.y,c->dst_origin.z)];break;
        }
        case 5:[encoder generateMipmapsForTexture:(id<MTLTexture>)((struct wmtcmd_blit_generate_mipmaps *)next)->texture];break;
        case 8: {
            struct wmtcmd_blit_fillbuffer *c=(void *)next;
            [encoder fillBuffer:(id<MTLBuffer>)c->buffer range:NSMakeRange(c->offset,c->length) value:c->value];break;
        }
        default:return (int32_t)0xc0000002;
        }
        next=next->next.ptr;
    }
    return 0;
}
