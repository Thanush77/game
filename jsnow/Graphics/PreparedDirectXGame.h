#ifndef JSNOW_PREPARED_DIRECTX_GAME_H
#define JSNOW_PREPARED_DIRECTX_GAME_H
#ifdef __OBJC__
#import <UIKit/UIKit.h>
#endif
#ifdef __cplusplus
extern "C" {
#endif
int jn_prepared_directx_game_run(const char *,const char *,const char *,int);
int jn_prepared_directx_game_key(unsigned,int);
int jn_prepared_directx_game_close(void);
#ifdef __OBJC__
UIView *jn_prepared_metal_surface_create(void);
#endif
#ifdef __cplusplus
}
#endif
#endif
