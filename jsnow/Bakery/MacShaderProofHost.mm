// SPDX-License-Identifier: GPL-3.0-or-later
#import <AppKit/AppKit.h>
#include "ShaderPixelProof.h"
#include <cstring>
int main(int argc,char **argv){@autoreleasepool{
 [NSApplication sharedApplication];[NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];[NSApp finishLaunching];
 const char *vertex=nullptr,*pixel=nullptr,*metadata=nullptr,*output=nullptr;
 for(int i=1;i+1<argc;i++){
  if(!strcmp(argv[i],"--vertex"))vertex=argv[++i];
  else if(!strcmp(argv[i],"--pixel"))pixel=argv[++i];
  else if(!strcmp(argv[i],"--metadata"))metadata=argv[++i];
  else if(!strcmp(argv[i],"--output"))output=argv[++i];
 }
 if(!vertex || !pixel || !metadata || !output)return 2;
 return jn_baked_shader_pixels(vertex,pixel,metadata,output);
}}
