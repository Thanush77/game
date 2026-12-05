/* Included by PreparedPE.c. One saved callback frame and one pending call,
 * independent of total entries. Ordinary callback/GDI/TLS modes are unchanged. */
static void dispose_enumeration(JNPreparedCallbackFrame *frame,int complete) {
    if(!frame->enumeration_owned)return;
    JNPreparedBoolEnumerator hooks=frame->enumerator;
    frame->enumeration_owned=0;memset(&frame->enumerator,0,sizeof(frame->enumerator));
    hooks.dispose(hooks.context,complete);
}
int jn_prepared_enumerate_callbacks(JNPreparedCPU *cpu,uint64_t target,size_t limit,const JNPreparedBoolEnumerator *hooks) {
    if(!cpu || !cpu->context)return 0;
    JNPreparedContext *context=cpu->context;
    if(!hooks || !hooks->next || !hooks->dispose || !limit || limit>4096 ||
       context->callback_depth>=CALLBACK_DEPTH || context->callbacks_queued ||
       atomic_load_explicit(&context->cancelled,memory_order_acquire) || !code_target(cpu,target))
        return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,target);
    uint64_t arguments[4]={0};int next=hooks->next(hooks->context,cpu,arguments);
    if(next<0 || next>1)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,target);
    if(!next) { hooks->dispose(hooks->context,1);return 1; }
    JNPreparedCallbackFrame *frame=context->callbacks+context->callback_depth;
    memset(frame,0,sizeof(*frame));frame->enumerator=*hooks;frame->enumeration_owned=1;
    frame->enumeration_limit=limit;frame->enumeration_calls=1;
    frame->calls[0].target=target;memcpy(frame->calls[0].arguments,arguments,sizeof(arguments));
    frame->count=1;context->callbacks_queued=1;return 1;
}
