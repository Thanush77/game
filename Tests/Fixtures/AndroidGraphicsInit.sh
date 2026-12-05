#!/bin/busybox sh
# Real guest DRM/VirGL buffer test; no Android framework, game or network.
set -eu
BB=/bin/busybox
fail() { echo "HALLOW_GUEST_GPU_FAIL $*"; $BB poweroff -f; exit 1; }
$BB mount -t proc proc /proc
$BB mount -t sysfs sysfs /sys
$BB mount -t tmpfs tmpfs /dev
$BB mknod /dev/console c 5 1
$BB mknod /dev/null c 1 3
for module in $($BB cat /hallow-graphics-modules); do
    $BB insmod "/modules/$module" || fail "module $module"
done
$BB mdev -s
[ -c /dev/dri/renderD128 ] || fail missing-render-node
exec /hallow-graphics-buffer
