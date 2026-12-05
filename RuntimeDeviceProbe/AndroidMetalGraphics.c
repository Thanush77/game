#include "AndroidMetalGraphics.h"
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef void *Display;
typedef void *Config;
typedef void *Context;
typedef void *Surface;
typedef unsigned Bool;
typedef int Int;
typedef unsigned Enum;

#define LOAD(handle,name,result,parameters) \
    result (*name) parameters = (result (*) parameters)dlsym(handle,#name); \
    if(!name){snprintf(report,capacity,"{\"passed\":false,\"failure\":\"Missing %s\"}",#name);return -1;}

int pc_android_metal_graphics(const char *directory,char *report,size_t capacity) {
    if(!directory || !report || capacity<1024)return -1;
    char path[4096];
    snprintf(path,sizeof(path),"%s/GLESv2.framework/GLESv2",directory);
    void *gl=dlopen(path,RTLD_NOW|RTLD_GLOBAL);
    snprintf(path,sizeof(path),"%s/EGL.framework/EGL",directory);
    void *egl=dlopen(path,RTLD_NOW|RTLD_GLOBAL);
    if(!gl || !egl){snprintf(report,capacity,"{\"passed\":false,\"failure\":\"ANGLE framework load\"}");return -1;}
    LOAD(egl,eglGetProcAddress,void *, (const char *));
    LOAD(egl,eglInitialize,Bool,(Display,Int *,Int *));
    LOAD(egl,eglBindAPI,Bool,(Enum));
    LOAD(egl,eglChooseConfig,Bool,(Display,const Int *,Config *,Int,Int *));
    LOAD(egl,eglCreatePbufferSurface,Surface,(Display,Config,const Int *));
    LOAD(egl,eglCreateContext,Context,(Display,Config,Context,const Int *));
    LOAD(egl,eglMakeCurrent,Bool,(Display,Surface,Surface,Context));
    LOAD(egl,eglDestroyContext,Bool,(Display,Context));
    LOAD(egl,eglDestroySurface,Bool,(Display,Surface));
    LOAD(egl,eglTerminate,Bool,(Display));
    LOAD(egl,eglGetError,Int,(void));
    LOAD(gl,glGetString,const unsigned char *,(Enum));
    LOAD(gl,glClearColor,void,(float,float,float,float));
    LOAD(gl,glClear,void,(Enum));
    LOAD(gl,glReadPixels,void,(Int,Int,Int,Int,Enum,Enum,void *));
    LOAD(gl,glFinish,void,(void));
    LOAD(gl,glGetError,Enum,(void));
    Display (*platformDisplay)(Enum,void *,const Int *)=(Display(*)(Enum,void*,const Int*))eglGetProcAddress("eglGetPlatformDisplayEXT");
    if(!platformDisplay){snprintf(report,capacity,"{\"passed\":false,\"failure\":\"ANGLE platform extension missing\"}");return -1;}
    // Explicit ANGLE Metal selection; never silently accept software GL.
    const Int platform[]={0x3203,0x3489,0x3038};
    Display display=platformDisplay(0x3202,NULL,platform);
    Int major=0,minor=0;Config config=NULL;Int count=0;
    const Int attributes[]={0x3033,1,0x3040,0x40,0x3024,8,0x3023,8,0x3022,8,0x3021,8,0x3038};
    const Int surfaceAttributes[]={0x3057,8,0x3056,8,0x3038};
    const Int contextAttributes[]={0x3098,3,0x3038};
    Surface surface=NULL;Context context=NULL;
    int passed=0,completed=0;unsigned char pixels[8*8*4]={0};
    char renderer[512]={0},version[256]={0};const char *failure="EGL initialization";
    if(!display || !eglInitialize(display,&major,&minor) || !eglBindAPI(0x30a0))goto done;
    failure="EGL ES3 RGBA8 configuration";
    if(!eglChooseConfig(display,attributes,&config,1,&count) || count!=1)goto done;
    for(int cycle=0;cycle<2;cycle++) {
        failure="EGL context/surface creation";
        surface=eglCreatePbufferSurface(display,config,surfaceAttributes);
        context=eglCreateContext(display,config,NULL,contextAttributes);
        if(!surface || !context || !eglMakeCurrent(display,surface,surface,context))goto done;
        const char *r=(const char*)glGetString(0x1f01),*v=(const char*)glGetString(0x1f02);
        failure="Renderer is not Metal";
        if(!r || !v || !strstr(r,"Metal"))goto done;
        snprintf(renderer,sizeof(renderer),"%s",r);snprintf(version,sizeof(version),"%s",v);
        // glReadPixels/Finish wait for actual GPU work. Check every pixel.
        glClearColor(0.25f,0.5f,0.75f,1.0f);glClear(0x4000);glFinish();
        glReadPixels(0,0,8,8,0x1908,0x1401,pixels);
        failure="GPU pixel readback";
        if(glGetError()!=0)goto done;
        for(unsigned i=0;i<sizeof(pixels);i++) {
            unsigned expected[]={64,128,191,255};int difference=(int)pixels[i]-(int)expected[i%4];
            if(difference < -1 || difference > 1)goto done;
        }
        failure="EGL context teardown";
        if(!eglMakeCurrent(display,NULL,NULL,NULL) || !eglDestroyContext(display,context))goto done;
        context=NULL;if(!eglDestroySurface(display,surface))goto done;surface=NULL;
        completed++;
    }
    passed=1;
done:;
    Int error=eglGetError();
    if(context){eglMakeCurrent(display,NULL,NULL,NULL);eglDestroyContext(display,context);}
    if(surface)eglDestroySurface(display,surface);
    if(display)eglTerminate(display);
    // Escape driver strings before embedding them in the bounded JSON report.
    for(char *p=renderer;*p;p++)if(*p=='"' || *p=='\\' || (unsigned char)*p<32)*p=' ';
    for(char *p=version;*p;p++)if(*p=='"' || *p=='\\' || (unsigned char)*p<32)*p=' ';
    snprintf(report,capacity,"{\"passed\":%s,\"failure\":\"%s\",\"renderer\":\"%s\",\"version\":\"%s\",\"contextsCreatedDestroyed\":%d,\"pixelsChecked\":%d,\"eglError\":%d,\"eglMajor\":%d,\"eglMinor\":%d}",
             passed?"true":"false",passed?"":failure,renderer,version,completed,completed*64,error,major,minor);
    // Frameworks remain loaded for the subsequent VM; no unsafe dlclose.
    return passed?0:-1;
}
