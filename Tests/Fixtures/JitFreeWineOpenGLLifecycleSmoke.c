// SPDX-License-Identifier: GPL-2.0-or-later
// Original Windows OpenGL DLL initialization and no-current-context semantics.
// Successful exit does not prove OpenGL or Direct3D rendering.
#include <windows.h>
#include <GL/gl.h>
void OpenGLLifecycleSmokeMain(void) {
    if(wglGetCurrentContext()!=NULL)ExitProcess(1);
    if(glGetError()!=GL_INVALID_OPERATION)ExitProcess(2);
    if(glGetString(GL_VENDOR)!=NULL)ExitProcess(3);
    ExitProcess(93);
}
