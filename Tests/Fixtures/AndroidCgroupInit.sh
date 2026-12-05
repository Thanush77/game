#!/bin/busybox sh
set -eu
BB=/bin/busybox
$BB mount -t proc proc /proc
$BB mount -t sysfs sysfs /sys
$BB mount -t tmpfs tmpfs /dev
$BB mknod /dev/console c 5 1
$BB mknod /dev/null c 1 3
/hallow-cgroup-check absent
/bin/busybox sh /hallow-cgroups.sh
/hallow-cgroup-check inherited
echo HALLOW_CGROUP_ORDER_FIX_PASS
$BB poweroff -f
