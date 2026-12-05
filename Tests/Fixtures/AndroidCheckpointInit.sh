#!/bin/busybox sh
# Owned kernel-only checkpoint fixture. No Android, game, Telegram or network.
set -eu
BB=/bin/busybox
$BB mount -t proc proc /proc
$BB mount -t sysfs sysfs /sys
$BB mount -t tmpfs tmpfs /dev
$BB mknod /dev/console c 5 1
$BB mknod /dev/null c 1 3
$BB insmod /modules/virtio_blk.ko
$BB mdev -s
[ -b /dev/vda ] || { echo HALLOW_CHECKPOINT_FAIL no-disk; exit 1; }
exec /hallow-checkpoint
