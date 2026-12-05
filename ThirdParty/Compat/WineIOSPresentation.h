/* SPDX-License-Identifier: LGPL-2.1-or-later */
#ifndef PC_WINE_IOS_PRESENTATION_H
#define PC_WINE_IOS_PRESENTATION_H
#include <math.h>
typedef struct { double x, y, width, height; } PCWinePresentationRect;
static inline PCWinePresentationRect pc_wine_game_fit(double width, double height,
                                                     double game_width, double game_height)
{
    PCWinePresentationRect empty = {0, 0, 0, 0};
    if (!isfinite(width) || !isfinite(height) || !isfinite(game_width) || !isfinite(game_height) ||
        width <= 0 || height <= 0 || game_width <= 0 || game_height <= 0) return empty;
    double scale = fmin(width / game_width, height / game_height);
    double w = game_width * scale, h = game_height * scale;
    return (PCWinePresentationRect){(width - w) / 2, (height - h) / 2, w, h};
}
#endif
