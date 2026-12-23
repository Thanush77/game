// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef JSNOW_PHASE0_TITLE_HOST_H
#define JSNOW_PHASE0_TITLE_HOST_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct {
    uint64_t steps, frames, duplicate_frames, audio_frames, nonzero_audio_samples;
    uint32_t width, height, active, connected;
    double server_time;
    float origin[3], angles[3], health;
    char map[64];
} JNTitleSnapshot;
/* One title per process; calls must be serialized on the engine's owning lane.
 * Failed initialization/execution poisons this process's title; never resume it.
 * Assets are the private verified title package; saves use a separate directory.
 */
int jn_title_open(const char *pak, const char *save_directory, unsigned fps);
int jn_title_step(uint16_t buttons, int16_t move_x, int16_t move_y,
                  int16_t look_x, int16_t look_y);
int jn_title_command(const char *trusted_console_command);
int jn_title_snapshot(JNTitleSnapshot *output);
const uint16_t *jn_title_pixels(void);
size_t jn_title_audio_copy(int16_t *output, size_t capacity_frames);
const char *jn_title_error(void);
int jn_title_close(void);
#ifdef __cplusplus
}
#endif
#endif
