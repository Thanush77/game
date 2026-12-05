"""One explicit host-deadline poll in a generated copy of pinned Box64 Run.

The downloaded upstream source is never changed. Checks run every 4096 outer
instruction dispatches, not inside long REP/helper operations or native calls.
"""


def patch_run(source):
    declaration = '#include "modrm.h"'
    loop = '    while(1) \n#endif\n    {'
    local = '    uintptr_t oldpage_exec = (uintptr_t)-1LL;'
    for anchor in (declaration, loop, local):
        if source.count(anchor) != 1:
            raise ValueError("Pinned interpreter poll anchor changed: " + repr(anchor))
    source = source.replace(declaration, declaration +
        '\nextern void jn_interpreter_poll(x64emu_t *, uintptr_t);')
    source = source.replace(local, local + '\n    uint32_t jsnow_poll_remaining = 0;')
    source = source.replace(loop, loop + '''
#ifndef TEST_INTERPRETER
        if (!jsnow_poll_remaining--) {
            jsnow_poll_remaining = 4095;
            jn_interpreter_poll(emu, addr);
        }
#endif''')
    return source
