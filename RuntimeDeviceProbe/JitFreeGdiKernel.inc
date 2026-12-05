// SPDX-License-Identifier: GPL-2.0-or-later
// Logical GDI object ownership and the pinned Wine AMD64 shared-table ABI.
// This does not create a device context, rasterize text, or present a frame.
static uint64_t gdi_handle(unsigned slot,const JFGdiObject *o) {
    unsigned unique=o->type|(o->stock ? 0x80 : 0)|(o->generation<<8);
    return (slot+32)|((uint64_t)unique<<16);
}
static int gdi_publish(uc_engine *uc,Process *p,unsigned slot,const JFGdiObject *o) {
    uint8_t entry[PC_JF_GDI_ENTRY_BYTES]={0},descriptor[PC_JF_GDI_SLOT_BYTES]={0};
    uint64_t address=p->gdi.table+PC_JF_GDI_TABLE_BYTES+slot*PC_JF_GDI_SLOT_BYTES;
    if(o->live) {
        memcpy(descriptor,o->data,o->bytes);
        loader_store(entry,address,8); // guest data pointer, never a native address
        loader_store(entry+8,o->stock ? 0 : kernel_pid(p)&0xffff,4);
        loader_store(entry+12,gdi_handle(slot,o)>>16,2);
        entry[14]=(uint8_t)(o->type&0x1f);
    }
    return check(uc,p,uc_mem_write(uc,address,descriptor,sizeof(descriptor))) &&
        check(uc,p,uc_mem_write(uc,p->gdi.table+(slot+32)*PC_JF_GDI_ENTRY_BYTES,entry,sizeof(entry)));
}
static JFGdiObject *gdi_object(Process *p,uint64_t handle,unsigned *slot) {
    if(!p->gdi.table || handle>UINT32_MAX)return NULL;
    unsigned index=(unsigned)handle&0xffff;
    if(index<32 || index-32>=PC_JF_GDI_OBJECT_LIMIT)return NULL;
    index-=32;JFGdiObject *o=&p->gdi.objects[index];
    if(!o->live || ((handle>>16) && handle!=gdi_handle(index,o)))return NULL;
    if(slot)*slot=index;
    return o;
}
static uint64_t gdi_allocate(uc_engine *uc,Process *p,unsigned type,const void *data,uint32_t bytes) {
    if(!p->gdi.table || !data || bytes>sizeof(p->gdi.objects[0].data))return 0;
    for(unsigned i=PC_JF_GDI_STOCK_COUNT;i<PC_JF_GDI_OBJECT_LIMIT;i++) {
        JFGdiObject *o=&p->gdi.objects[i];
        if(o->live || o->retired)continue;
        JFGdiObject next={.live=1,.type=type,.generation=o->generation+1,.bytes=bytes};
        memcpy(next.data,data,bytes);
        if(!gdi_publish(uc,p,i,&next))return 0;
        *o=next;return gdi_handle(i,o);
    }
    user_error(uc,p,8);return 0;
}
static void gdi_font(JFGdiObject *o,int height,int width,int weight,unsigned charset,
    unsigned pitch,const char *face) {
    o->type=0x0a;o->bytes=92;
    loader_store(o->data,(uint32_t)height,4);loader_store(o->data+4,(uint32_t)width,4);
    loader_store(o->data+16,(uint32_t)weight,4);o->data[23]=(uint8_t)charset;o->data[27]=(uint8_t)pitch;
    for(unsigned i=0;i<31 && face[i];i++)loader_store(o->data+28+2*i,(unsigned char)face[i],2);
}
static int gdi_initialize(uc_engine *uc,Process *p) {
    if(p->gdi.table)return 1;
    if(!check(uc,p,pc_jf_environment_create_gdi_table(p->environment,&p->gdi.table)))return 0;
    static const uint32_t colors[]={0xffffff,0xc0c0c0,0x808080,0x404040,0,0};
    for(unsigned i=0;i<PC_JF_GDI_STOCK_COUNT;i++) {
        JFGdiObject *o=&p->gdi.objects[i];o->live=1;o->stock=1;
        if(i<6 || i==18) {
            o->type=0x10;o->bytes=16;loader_store(o->data,i==5 ? 1 : 0,4);
            loader_store(o->data+4,i==18 ? 0xffffff : colors[i],4);
        } else if((i>=6 && i<=8) || i==19) {
            o->type=0x30;o->bytes=16;loader_store(o->data,i==8 ? 5 : 0,4);
            loader_store(o->data+4,i==8 ? 1 : 0,4);loader_store(o->data+12,i==6 ? 0xffffff : 0,4);
        } else if(i==15) {
            o->type=8;o->bytes=2;loader_store(o->data,20,2);
        } else if(i==20) {
            o->type=9;o->bytes=32;loader_store(o->data+4,1,4);loader_store(o->data+8,1,4);
            loader_store(o->data+12,2,4);loader_store(o->data+16,1,2);loader_store(o->data+18,1,2);
        } else {
            switch(i) {
            case 9:case 10:gdi_font(o,12,0,400,255,0x31,"");break;
            case 11:case 16:case 22:gdi_font(o,i==11 ? 12 : 16,0,400,0,0x31,"Courier");break;
            case 12:gdi_font(o,12,0,400,0,0x22,"MS Sans Serif");break;
            case 13:case 21:gdi_font(o,16,7,700,0,0x22,"System");break;
            case 14:gdi_font(o,16,0,700,0,0x22,"System");break;
            case 17:case 23:gdi_font(o,-11,0,400,0,0x22,"MS Shell Dlg");break;
            default:return 0;
            }
            if(i==9 || i>=21) {
                int32_t height=(int32_t)loader_u32(o->data);
                int64_t scaled=(int64_t)height*p->user.dpi;
                height=(int32_t)((scaled+(scaled<0 ? -48 : 48))/96);
                loader_store(o->data,(uint32_t)height,4);
            }
        }
        if(!gdi_publish(uc,p,i,o))return 0;
    }
    return 1;
}
static int gdi_nt_call(uc_engine *uc,Process *p,uint32_t number,const uint64_t *a,uint64_t *value) {
    if(!p->gdi.table)return 0;
    switch(number) {
    case 0x11c7: { // NtGdiExtGetObjectW
        *value=0;JFGdiObject *o=gdi_object(p,a[0],NULL);
        if(!o)return 1;
        if(!a[2]) { *value=o->bytes;return 1; }
        int32_t count=(int32_t)a[1];
        if(count<0) { user_error(uc,p,87);return 1; }
        unsigned bytes=(unsigned)count;const void *data=o->data;uint8_t extended[32]={0};
        if(o->type==0x30 || o->type==9) {
            if(bytes<o->bytes)return 1;
            if(o->type==0x30 && loader_u32(o->data)==5 && bytes==sizeof(extended)) {
                loader_store(extended,5,4);data=extended;
            } else bytes=o->bytes;
        } else if(bytes>o->bytes)bytes=o->bytes;
        if(!bytes)return 1;
        if(a[2]<=0xffff) { user_error(uc,p,998);return 1; }
        if(user_write(uc,p,a[2],data,bytes))*value=bytes;
        return 1;
    }
    case 0x118f: { // NtGdiDeleteObjectApp
        *value=0;unsigned slot=0;JFGdiObject *o=gdi_object(p,a[0],&slot);
        if(!o)return 1;
        if(o->stock) { *value=1;return 1; }
        JFGdiObject next={.generation=o->generation,.retired=o->generation==255};
        if(gdi_publish(uc,p,slot,&next)) { *o=next;*value=1; }
        return 1;
    }
    case 0x10bf: { // NtGdiCreateSolidBrush
        uint8_t brush[16]={0};loader_store(brush+4,(uint32_t)a[0],4);
        *value=gdi_allocate(uc,p,0x10,brush,sizeof(brush));return 1;
    }
    case 0x10ba: { // NtGdiCreatePen
        *value=0;int32_t style=(int32_t)a[0],width=(int32_t)a[1];
        if(a[3]) { user_error(uc,p,120);return 1; }
        if(style==5) { *value=gdi_handle(8,&p->gdi.objects[8]);return 1; }
        if(style<0 || style>6 || width==INT32_MIN) { user_error(uc,p,87);return 1; }
        uint8_t pen[16]={0};loader_store(pen,(uint32_t)style,4);
        loader_store(pen+4,(uint32_t)(width<0 ? -width : width),4);loader_store(pen+12,(uint32_t)a[2],4);
        *value=gdi_allocate(uc,p,0x30,pen,sizeof(pen));return 1;
    }
    case 0x1233: { // NtGdiHfontCreate: the original LOGFONTW, not synthetic metrics.
        *value=0;uint32_t bytes=(uint32_t)a[1];uint8_t font[92];
        if(bytes!=92 && bytes!=348 && bytes!=420) { user_error(uc,p,87);return 1; }
        if(a[2] || a[3] || a[4]) { user_error(uc,p,120);return 1; }
        if(!user_read(uc,p,a[0],font,sizeof(font)))return 1;
        *value=gdi_allocate(uc,p,0x0a,font,sizeof(font));return 1;
    }
    default:return 0;
    }
}
