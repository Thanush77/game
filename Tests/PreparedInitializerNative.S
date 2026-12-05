/* Owned MXCSR observation wrappers; original game instructions are untouched.
 * The existing entry/capture assembly owns the general/vector register ABI. */
.text
.globl _jn_owned_initializer_enter
_jn_owned_initializer_enter:
 stmxcsr _jn_owned_initializer_host_mxcsr(%rip)
 ldmxcsr _jn_owned_native_input+416(%rip)
 jmp _jn_owned_native_enter
.globl _jn_owned_initializer_return
_jn_owned_initializer_return:
 stmxcsr _jn_owned_native_output+416(%rip)
 ldmxcsr _jn_owned_initializer_host_mxcsr(%rip)
 jmp _jn_owned_native_return
.globl _jn_owned_initializer_unknown
_jn_owned_initializer_unknown:
 stmxcsr _jn_owned_native_output+416(%rip)
 ldmxcsr _jn_owned_initializer_host_mxcsr(%rip)
 jmp _jn_owned_native_helper
