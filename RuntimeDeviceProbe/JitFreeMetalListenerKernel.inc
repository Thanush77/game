// SPDX-License-Identifier: GPL-2.0-or-later
// DXMT's listener is a guest service thread, not a native CFRunLoop blocking
// our sole interpreter thread. Park its saved context until destruction.
// Notifications use actual MTLSharedEvent.signaledValue, checked at scheduler
// boundaries. No GPU completion is guessed and no host callback enters a VM.
static _Atomic uint64_t metal_listener_serial=1;
static JFMetalListener *metal_listener_find(Process *p,uint64_t handle) {
    if(!handle)return NULL;
    for(unsigned i=0;i<JF_METAL_LISTENER_LIMIT;i++)
        if(p->metal_listeners[i].handle==handle)return &p->metal_listeners[i];
    return NULL;
}
static uint32_t metal_notification_release(Process *p,JFMetalNotification *n) {
    if(!n->listener)return 0;
    uint32_t status=pc_jf_metal_unpin_shared_event(p->metal,&n->event);
    if(status)return status; // Retain both records for safe cleanup retry.
    p->objects[n->object_index].async_references--;
    memset(n,0,sizeof(*n));p->metal_notification_count--;return 0;
}
static uint32_t metal_listener_destroy(Process *p,JFMetalListener *listener) {
    // The void DXMT thunk cannot act on a failed native release. Resume first,
    // cancel delivery immediately, and retain failed leases for cleanup retry.
    // Otherwise ~CommandQueue.join() waits forever on the parked service thread.
    listener->cancelled=1;
    if(listener->thread_plus_one) {
        JFThread *t=&p->threads[listener->thread_plus_one-1];
        if(t->metal_listener==listener->handle) {
            t->metal_listener=0;
            if(t->state==JF_WAITING)t->state=JF_RUNNABLE;
        }
    }
    uint32_t failure=0;
    for(unsigned i=0;i<JF_METAL_NOTIFICATION_LIMIT;i++) {
        JFMetalNotification *n=&p->metal_notifications[i];
        if(n->listener==listener->handle) {
            uint32_t status=metal_notification_release(p,n);if(status && !failure)failure=status;
        }
    }
    if(failure)return failure;
    memset(listener,0,sizeof(*listener));return 0;
}
static uint32_t metal_notifications_cleanup(Process *p) {
    for(unsigned i=0;i<JF_METAL_LISTENER_LIMIT;i++)if(p->metal_listeners[i].handle) {
        uint32_t status=metal_listener_destroy(p,&p->metal_listeners[i]);if(status)return status;
    }
    return 0;
}
static uint32_t metal_listener_call(uc_engine *uc,Process *p,uint32_t code,uint64_t arguments) {
    if(!p->metal || !p->scheduler_active || p->callback_depth)return NT_NOT_IMPLEMENTED;
    size_t bytes=code==104 ? 32 : 8;
    uint64_t a[4]={0};
    if(code==108) {
        if(!guest_access(p,arguments,8,UC_PROT_WRITE))return NT_ACCESS_VIOLATION;
        unsigned slot=0;while(slot<JF_METAL_LISTENER_LIMIT && p->metal_listeners[slot].handle)slot++;
        if(slot==JF_METAL_LISTENER_LIMIT) {
            uint32_t status=kernel_put(uc,p,arguments,0,8);return status ? status : NT_NO_MEMORY;
        }
        uint64_t serial=atomic_load_explicit(&metal_listener_serial,memory_order_relaxed);
        do {
            if(!serial || serial>=UINT64_C(0x00ffffffffffffff))return NT_NO_MEMORY;
        } while(!atomic_compare_exchange_weak_explicit(&metal_listener_serial,&serial,serial+1,
                    memory_order_relaxed,memory_order_relaxed));
        uint64_t handle=UINT64_C(0x4c00000000000000)|serial;
        uint32_t status=kernel_put(uc,p,arguments,handle,8);
        if(!status)p->metal_listeners[slot]=(JFMetalListener){.handle=handle};
        return status;
    }
    if(!kernel_read(uc,p,arguments,a,bytes))return NT_ACCESS_VIOLATION;
    if((code==109 || code==110) && !a[0])return 0; // Original nullable lifecycle calls.
    JFMetalListener *listener=metal_listener_find(p,a[code==104 ? 2 : 0]);
    if(!listener)return NT_INVALID_HANDLE;
    if(listener->cancelled && code!=110)return NT_INVALID_HANDLE;
    if(code==109) {
        if(listener->thread_plus_one)return 0; // Original one-time start CAS.
        JFThread *t=&p->threads[p->current_thread];
        if(t->state!=JF_RUNNABLE || t->metal_listener)return NT_INVALID_PARAMETER;
        listener->thread_plus_one=p->current_thread+1;
        t->metal_listener=listener->handle;t->state=JF_WAITING;
        t->wait_count=0;t->wait_deadline=UINT64_MAX;t->delay_only=0;t->alert_waiting=0;
        p->yield_requested=1;p->metal_notification_poll=0;
        return 0; // The gate stores this result, but no guest instruction runs until destroy.
    }
    if(code==110)return metal_listener_destroy(p,listener);
    if(code!=104)return NT_NOT_IMPLEMENTED;
    // Pinned pack(8): shared_event, Windows event handle, listener, value.
    JFObject *event=kernel_object(p,a[1]);
    if(!event)return NT_INVALID_HANDLE;
    if(event->type!=JF_OBJECT_AUTO_EVENT && event->type!=JF_OBJECT_MANUAL_EVENT)return 0xc0000024U;
    unsigned slot=0;while(slot<JF_METAL_NOTIFICATION_LIMIT && p->metal_notifications[slot].listener)slot++;
    if(slot==JF_METAL_NOTIFICATION_LIMIT)return NT_NO_MEMORY;
    uint32_t status=pc_jf_metal_pin_shared_event(p->metal,a[0]);if(status)return status;
    event->async_references++;
    p->metal_notifications[slot]=(JFMetalNotification){listener->handle,a[0],a[3],(unsigned)(event-p->objects)};
    p->metal_notification_count++;p->metal_notification_poll=0;
    return 0;
}
static uint32_t metal_notifications_poll(uc_engine *uc,Process *p,uint64_t now,uint64_t *wake) {
    if(!p->metal_notification_count)return 0;
    int due=now>=p->metal_notification_poll,active=0;
    for(unsigned i=0;i<JF_METAL_NOTIFICATION_LIMIT;i++) {
            JFMetalNotification *n=&p->metal_notifications[i];if(!n->listener)continue;
            JFMetalListener *l=metal_listener_find(p,n->listener);
            if(!l || l->cancelled || !l->thread_plus_one)continue;
            JFThread *t=&p->threads[l->thread_plus_one-1];
            if(t->state!=JF_WAITING || t->suspended || t->metal_listener!=l->handle)continue;
            active=1;if(!due)continue;
            uint64_t value=0;uint32_t status=pc_jf_metal_shared_event_value(p->metal,n->event,&value);
            if(status)return status;
            if(value<n->value)continue;
            JFObject *event=&p->objects[n->object_index];
            status=metal_notification_release(p,n);if(status)return status;
            event->value=1;
            // Dispatch each completion separately so two auto-reset signals
            // can release two existing waiters, exactly like two NtSetEvent calls.
            if(!kernel_wake_waiters(uc,p))return NT_NO_MEMORY;
    }
    if(due)p->metal_notification_poll=now>UINT64_MAX-1000 ? UINT64_MAX : now+1000;
    if(wake && active && p->metal_notification_count && p->metal_notification_poll<*wake)*wake=p->metal_notification_poll;
    return 0;
}
