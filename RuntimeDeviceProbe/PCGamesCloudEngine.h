// SPDX-License-Identifier: GPL-2.0-or-later
// Connects cloud-backed game files to the engine's file reads.
#ifndef PC_GAMES_CLOUD_ENGINE_H
#define PC_GAMES_CLOUD_ENGINE_H
#include "PCGamesCloudFiles.h"
// Every engine read of a registered placeholder first makes its bytes present.
// NULL detaches. The cache must outlive every engine that may still read.
void pc_games_cloud_attach(PCCloudFiles *);
#endif
