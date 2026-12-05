// SPDX-License-Identifier: GPL-2.0-or-later
#include "PCGamesCloudEngine.h"
#include "JitFreeFileSystem.h"
static uint32_t prepare(void *context,int fd,uint64_t offset,uint64_t length) {
    return pc_cloud_files_prepare(context,fd,offset,length);
}
void pc_games_cloud_attach(PCCloudFiles *cloud) {
    pc_jf_files_set_read_hook(cloud ? prepare : NULL,cloud);
}
