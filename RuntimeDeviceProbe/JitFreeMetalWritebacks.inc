// SPDX-License-Identifier: GPL-2.0-or-later
// Bounded copied-blit readback. Only a matching real GPU completion publishes.
static uint32_t drop_writebacks(PCJitFreeMetalBridge *b,Object *command) {
    for(unsigned i=0;i<command->writeback_count;i++) {
        BufferWriteback *w=&command->writebacks[i];
        uint32_t s=release_dependency(b,&w->buffer);if(s)return s;
        if(w->baseline){b->writeback_bytes-=(size_t)w->length;free(w->baseline);w->baseline=NULL;}
    }
    command->writeback_count=0;return SUCCESS;
}
#ifdef PC_JF_METAL_GAME_RENDER
static uint32_t mark_buffer_writeback(PCJitFreeMetalBridge *b,Object *command,Object *buffer,uint64_t offset,uint64_t length) {
    if(!b->copied_buffers || !buffer->buffer_contents || !length)return SUCCESS;
    if(command->commit_state || command->writeback_published || offset>buffer->buffer_length || length>buffer->buffer_length-offset)return INVALID_PARAMETER;
    for(unsigned i=0;i<command->writeback_count;i++)if(command->writebacks[i].buffer==buffer->handle) {
        BufferWriteback *w=&command->writebacks[i];uint64_t end=offset+length,old_end=w->offset+w->length;
        // A failed commit may already have allocated a baseline. Its size
        // must not be changed by subsequently encoded commands.
        if(w->baseline)return INVALID_PARAMETER;
        if(offset<w->offset)w->offset=offset;w->length=(end>old_end?end:old_end)-w->offset;return SUCCESS;
    }
    if(command->writeback_count==MAX_WRITEBACK_BUFFERS)return INSUFFICIENT_RESOURCES;
    unsigned total=0;for(unsigned i=0;i<b->limit;i++)if(b->objects[i].kind==COMMAND_BUFFER && !b->objects[i].writeback_published)total+=b->objects[i].writeback_count;
    if(total>=256)return INSUFFICIENT_RESOURCES;
    uint32_t s=retain_dependency(b,buffer);if(s)return s;
    command->writebacks[command->writeback_count++]=(BufferWriteback){buffer->handle,offset,length,NULL};return SUCCESS;
}
#endif
static int32_t prepare_writebacks(PCJitFreeMetalBridge *b,Object *command,const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    *status=SUCCESS;
    for(unsigned i=0;i<command->writeback_count;i++) {
        BufferWriteback *w=&command->writebacks[i];Object *buffer=by_handle(b,w->buffer);
        uint64_t source=buffer?(buffer->buffer_guest?buffer->buffer_guest:buffer->buffer_mapping):0;
        if(!buffer || !source || w->length>8ULL*1024*1024 || !m->access(m->context,source+w->offset,(size_t)w->length,PC_JF_METAL_READ)) { *status=ACCESS_VIOLATION;return 0; }
        if(!w->baseline) {
            if(w->length>32ULL*1024*1024-b->writeback_bytes){*status=INSUFFICIENT_RESOURCES;return 0;}
            w->baseline=malloc((size_t)w->length);if(!w->baseline){*status=INSUFFICIENT_RESOURCES;return 0;}
            b->writeback_bytes+=(size_t)w->length;
        }
        int32_t e=m->read(m->context,source+w->offset,w->baseline,(size_t)w->length);if(e)return e;
    }
    return 0;
}
// A new upload must not overwrite an outstanding GPU destination with its
// stale CPU shadow. Detect CPU changes first; upload skips those GPU ranges.
static int32_t check_pending_writebacks(PCJitFreeMetalBridge *b,const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    for(unsigned i=0;i<b->limit;i++) {
        Object *c=&b->objects[i];if(c->kind!=COMMAND_BUFFER || c->commit_state!=1 || c->writeback_published)continue;
        for(unsigned j=0;j<c->writeback_count;j++) {
            BufferWriteback *w=&c->writebacks[j];Object *buffer=by_handle(b,w->buffer);
            uint64_t source=buffer?(buffer->buffer_guest?buffer->buffer_guest:buffer->buffer_mapping):0;
            if(!source || !w->baseline || !m->access(m->context,source+w->offset,(size_t)w->length,PC_JF_METAL_READ)){*status=ACCESS_VIOLATION;return 0;}
            uint8_t *copy=malloc((size_t)w->length);if(!copy){*status=INSUFFICIENT_RESOURCES;return 0;}
            int32_t e=m->read(m->context,source+w->offset,copy,(size_t)w->length);
            int changed=!e&&memcmp(copy,w->baseline,(size_t)w->length);free(copy);
            if(e)return e;if(changed){*status=INVALID_PARAMETER;return 0;}
        }
    }
    return 0;
}
static int32_t publish_writebacks(PCJitFreeMetalBridge *b,Object *command,const PCJitFreeMetalGuestMemory *m,uint32_t *status) {
    if(command->writeback_published || !command->writeback_count)return 0;
    for(unsigned i=0;i<command->writeback_count;i++) {
        BufferWriteback *w=&command->writebacks[i];Object *buffer=by_handle(b,w->buffer);
        uint64_t source=buffer?(buffer->buffer_guest?buffer->buffer_guest:buffer->buffer_mapping):0;
        if(!source || !w->baseline || !m->access(m->context,source+w->offset,(size_t)w->length,PC_JF_METAL_READ|PC_JF_METAL_WRITE)){*status=ACCESS_VIOLATION;return 0;}
        // Unknown ordering between two still-unpublished overlapping writers
        // is explicit unsupported behavior, never a guessed completion.
        for(unsigned k=0;k<b->limit;k++) {
            Object *other=&b->objects[k];if(other==command || other->kind!=COMMAND_BUFFER || other->commit_state!=1 || other->writeback_published)continue;
            for(unsigned z=0;z<other->writeback_count;z++) {
                BufferWriteback *ow=&other->writebacks[z];
                if(ow->buffer==w->buffer && spans_overlap(ow->offset,(size_t)ow->length,w->offset,(size_t)w->length)){*status=NOT_IMPLEMENTED;return 0;}
            }
        }
        uint8_t *copy=malloc((size_t)w->length);if(!copy){*status=INSUFFICIENT_RESOURCES;return 0;}
        int32_t e=m->read(m->context,source+w->offset,copy,(size_t)w->length);int changed=!e&&memcmp(copy,w->baseline,(size_t)w->length);free(copy);
        if(e)return e;if(changed){*status=INVALID_PARAMETER;return 0;}
    }
    for(unsigned i=0;i<command->writeback_count;i++) {
        BufferWriteback *w=&command->writebacks[i];Object *buffer=by_handle(b,w->buffer);
        uint64_t source=buffer->buffer_guest?buffer->buffer_guest:buffer->buffer_mapping;
        int32_t e=m->write(m->context,source+w->offset,(uint8_t *)buffer->buffer_contents+w->offset,(size_t)w->length);if(e)return e;
    }
    command->writeback_published=1;return 0;
}
