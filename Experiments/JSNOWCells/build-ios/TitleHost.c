// SPDX-License-Identifier: GPL-3.0-or-later
// Original single-title host for the pinned Quake-compatible source adapter.
// The engine and game logic run on the machine calling this API, not Telegram.
#include "TitleHost.h"
#include "libretro.h"
#include "quakedef.h"
#include "client.h"
#include "server.h"
#include "cmd.h"
#include <stdio.h>
#include <setjmp.h>
#include <sys/stat.h>
#include <sys/sysctl.h>
#include <TargetConditionals.h>
#if TARGET_OS_IPHONE
#include <os/proc.h>
#else
#include <mach/mach.h>
#endif

static jmp_buf boundary;
static int guarded, opened, used, poisoned, busy;
static char error_text[1024], saves[4096], rate[4];
static uint16_t frame[1920*1200], buttons_now;
static int16_t axes[2][2], audio[8192*2];
static size_t audio_count;
static JNTitleSnapshot counters;

static void fatal(const char *reason) {
    snprintf(error_text, sizeof(error_text), "%s", reason);
    poisoned = 1;
    if (guarded) longjmp(boundary, 1);
}
static void log_message(enum retro_log_level level, const char *format, ...) {
    char message[1024]; va_list ap;
    va_start(ap, format); vsnprintf(message, sizeof(message), format, ap); va_end(ap);
    fputs(message, stderr);
    // The upstream Sys_Error logs at ERROR but returns. Stop at the C host
    // boundary instead; never continue a potentially invalid engine state.
    if (level >= RETRO_LOG_ERROR) fatal(message);
}
static bool environment(unsigned command, void *data) {
    switch (command) {
    case RETRO_ENVIRONMENT_GET_LOG_INTERFACE:
        ((struct retro_log_callback *)data)->log = log_message; return true;
    case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:
        return *(enum retro_pixel_format *)data == RETRO_PIXEL_FORMAT_RGB565;
    case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY:
        *(const char **)data = saves; return true;
    case RETRO_ENVIRONMENT_GET_VARIABLE: {
        struct retro_variable *v = data;
        if (!strcmp(v->key,"tyrquake_framerate")) v->value = rate;
        else if (!strcmp(v->key,"tyrquake_resolution")) v->value = "320x200";
        else if (!strcmp(v->key,"tyrquake_rumble")) v->value = "disabled";
        else if (!strcmp(v->key,"tyrquake_renderer")) v->value = "software";
        else { v->value = NULL; return false; }
        return true;
    }
    case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE:
        *(bool *)data = false; return true;
    case RETRO_ENVIRONMENT_GET_CORE_OPTIONS_VERSION:
        *(unsigned *)data = 0; return true;
    case RETRO_ENVIRONMENT_GET_INPUT_BITMASKS: return true;
    case RETRO_ENVIRONMENT_GET_TARGET_REFRESH_RATE:
        *(float *)data = (float)atoi(rate); return true;
    case RETRO_ENVIRONMENT_GET_AUDIO_VIDEO_ENABLE:
        *(int *)data = 3; return true;
    case RETRO_ENVIRONMENT_GET_MEMORY_STATUS: {
        struct retro_memory_status *m = data;
        uint64_t total=0; size_t size=sizeof(total);
        if (sysctlbyname("hw.memsize",&total,&size,NULL,0)) return false;
#if TARGET_OS_IPHONE
        size_t available=os_proc_available_memory();
        if (!available) return false;
        m->free=available;
#else
        vm_statistics64_data_t vm; mach_msg_type_number_t count=HOST_VM_INFO64_COUNT;
        mach_port_t host=mach_host_self(); vm_size_t page=0;
        kern_return_t status=host_page_size(host,&page);
        if (status==KERN_SUCCESS) status=host_statistics64(host,HOST_VM_INFO64,(host_info64_t)&vm,&count);
        mach_port_deallocate(mach_task_self(),host);
        if (status!=KERN_SUCCESS) return false;
        m->free=(uint64_t)vm.free_count*page;
#endif
        m->total=total; return true;
    }
    case RETRO_ENVIRONMENT_SET_VARIABLES:
    case RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS:
    case RETRO_ENVIRONMENT_SET_CONTROLLER_INFO:
    case RETRO_ENVIRONMENT_SET_KEYBOARD_CALLBACK:
    case RETRO_ENVIRONMENT_SET_GEOMETRY:
    case RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO:
        return true;
    case RETRO_ENVIRONMENT_SHUTDOWN:
        fatal("Engine requested shutdown"); return true;
    default: return false;
    }
}
static void video(const void *pixels, unsigned width, unsigned height, size_t pitch) {
    if (!pixels) { counters.duplicate_frames++; return; }
    if (!width || !height || width>1920 || height>1200 || pitch<2*width) {
        fatal("Framebuffer contract rejected"); return;
    }
    for (unsigned y=0;y<height;y++)
        memcpy(frame+(size_t)y*width,(const unsigned char *)pixels+y*pitch,2*width);
    counters.width=width; counters.height=height; counters.frames++;
}
static size_t samples(const int16_t *data, size_t frames) {
    if (frames>8192) { fatal("Audio batch exceeds host bound"); return 0; }
    memcpy(audio,data,frames*2*sizeof(*data)); audio_count=frames;
    counters.audio_frames+=frames;
    for (size_t i=0;i<frames*2;i++) counters.nonzero_audio_samples+=(data[i]!=0);
    return frames;
}
static void sample(int16_t left, int16_t right) {
    int16_t values[2]={left,right}; (void)samples(values,1);
}
static void poll(void) {}
static int16_t input(unsigned port, unsigned device, unsigned index, unsigned id) {
    if (port) return 0;
    if (device==RETRO_DEVICE_JOYPAD) {
        if (id==RETRO_DEVICE_ID_JOYPAD_MASK) return (int16_t)buttons_now;
        return id<16 ? !!(buttons_now & (1u<<id)) : 0;
    }
    if (device==RETRO_DEVICE_ANALOG && index<2 && id<2) return axes[index][id];
    return 0;
}
#define ENTER() do { if (busy || poisoned) return -1; busy=1; guarded=1; \
    if (setjmp(boundary)) { guarded=0; busy=0; return -1; } } while (0)
#define LEAVE() do { guarded=0; busy=0; } while (0)

int jn_title_open(const char *pak, const char *directory, unsigned fps) {
    struct stat st;
    if (used || !pak || !directory || (fps!=30 && fps!=60 && fps!=120) || strlen(directory)>=sizeof(saves)
        || stat(pak,&st) || !S_ISREG(st.st_mode) || stat(directory,&st) || !S_ISDIR(st.st_mode)) {
        snprintf(error_text,sizeof(error_text),"Title open contract rejected"); return -1;
    }
    ENTER(); used=1; snprintf(saves,sizeof(saves),"%s",directory); snprintf(rate,sizeof(rate),"%u",fps);
    retro_set_environment(environment); retro_set_video_refresh(video);
    retro_set_audio_sample(sample); retro_set_audio_sample_batch(samples);
    retro_set_input_poll(poll); retro_set_input_state(input); retro_init();
    struct retro_game_info content={pak,NULL,0,NULL};
    if (!retro_load_game(&content)) fatal("Original content load failed");
    retro_set_controller_port_device(0,RETRO_DEVICE_SUBCLASS(RETRO_DEVICE_ANALOG,2));
    opened=1; LEAVE(); return 0;
}
int jn_title_step(uint16_t buttons,int16_t mx,int16_t my,int16_t lx,int16_t ly) {
    if (!opened) return -1;
    ENTER(); buttons_now=buttons; axes[0][0]=mx; axes[0][1]=my; axes[1][0]=lx; axes[1][1]=ly;
    audio_count=0; retro_run(); counters.steps++; LEAVE(); return 0;
}
int jn_title_command(const char *command) {
    if (!opened || !command || strlen(command)>512) return -1;
    ENTER(); Cbuf_AddText(command); Cbuf_AddText("\n"); LEAVE(); return 0;
}
int jn_title_snapshot(JNTitleSnapshot *output) {
    if (!opened || !output || busy || poisoned) return -1;
    *output=counters; output->active=sv.active; output->connected=cls.signon;
    output->server_time=sv.time; snprintf(output->map,sizeof(output->map),"%s",sv.name);
    if (sv.active && svs.clients && svs.clients[0].edict) {
        edict_t *player=svs.clients[0].edict;
        memcpy(output->origin,player->v.origin,sizeof(output->origin)); output->health=player->v.health;
    }
    memcpy(output->angles,cl.viewangles,sizeof(output->angles)); return 0;
}
const uint16_t *jn_title_pixels(void) { return !busy && !poisoned && counters.frames ? frame : NULL; }
size_t jn_title_audio_copy(int16_t *output, size_t capacity) {
    if (busy || poisoned || !output || capacity<audio_count) return 0;
    memcpy(output,audio,audio_count*2*sizeof(*output)); return audio_count;
}
const char *jn_title_error(void) { return error_text; }
int jn_title_close(void) {
    if (!opened) return -1;
    ENTER(); retro_unload_game(); retro_deinit(); opened=0; LEAVE(); return 0;
}
