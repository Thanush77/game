#!/bin/busybox sh
# Build-time Android compiler experiment. Never starts Android services, a
# phone VM, or a game. The source Android disk is attached read-only.
set -eu
BB=/bin/busybox
export PATH=/bin
fail() { echo "HALLOW_ANDROID_APP_AOT_FAILED $*"; $BB poweroff -f; exit 1; }
$BB mount -t proc proc /proc
$BB mount -t sysfs sysfs /sys
$BB mount -t tmpfs tmpfs /dev
$BB mknod /dev/console c 5 1
$BB mknod /dev/null c 1 3
$BB mknod /dev/zero c 1 5
$BB mknod /dev/random c 1 8
$BB mknod /dev/urandom c 1 9
for module in $($BB cat /modules.list); do
    $BB insmod "/modules/$module" || fail "module $module"
done
$BB mdev -s
$BB mount -t ext4 -o ro /dev/vda /android || fail "read-only system mount"
$BB mount -t tmpfs -o size=128m tmpfs /android/data
$BB mount -t tmpfs tmpfs /android/apex
$BB mount -t tmpfs tmpfs /android/linkerconfig
$BB mount -t 9p -o trans=virtio,version=9p2000.L,msize=262144 hallowAot /android/hallow
while read -r directory name; do
    apex="/android/system/apex/$directory"
    target="/android/apex/$name"
    $BB mkdir -p "$target"
    $BB mount -o bind "$apex" "$target"
done < /android/hallow/apex-mounts.txt
$BB cp /android/hallow/apex-info-list.xml /android/apex/apex-info-list.xml
# Keep the bootstrap's own /dev/null available when its shell starts the
# background logger. This helper uses chroot, not switch_root.
for name in dev proc sys; do $BB mount -o bind "/$name" "/android/$name"; done
export ANDROID_ROOT=/system ANDROID_DATA=/data ANDROID_ART_ROOT=/apex/com.android.art
export ANDROID_I18N_ROOT=/apex/com.android.i18n ANDROID_TZDATA_ROOT=/apex/com.android.tzdata
export ANDROID_LOG_TAGS='*:i'
# This is a standalone build tool, not an Android boot. Supply a process-local
# linker namespace instead of invoking the device-config generator without
# Android's property service. All libraries come from the same read-only image.
$BB cp /android/hallow/ld.config.txt /android/linkerconfig/ld.config.txt
# ART reports target-side errors through logd, even for a standalone compiler.
# Collect its real log records rather than treating an empty stderr as success.
$BB mkdir -p /android/dev/socket /android/data/misc/logd
$BB chroot /android /system/bin/logd > /android/hallow/logd-start.log 2>&1 &
attempt=0
while [ ! -S /android/dev/socket/logdr ] || [ ! -S /android/dev/socket/logdw ]; do
    attempt=$((attempt+1))
    if [ "$attempt" -ge 20 ]; then
        $BB cat /android/hallow/logd-start.log
        fail "compiler log service unavailable"
    fi
    $BB sleep 1
done
$BB chroot /android /system/bin/logcat -b all -v threadtime \
    > /android/hallow/android-compiler.log 2>&1 &
echo HALLOW_ANDROID_APP_AOT_COMPILER_BEGIN
code=0
$BB chroot /android /system/bin/sh /hallow/compile.sh || code=$?
[ "$code" = 0 ] || fail "compiler exit=$code"
echo HALLOW_ANDROID_APP_AOT_FINISHED
$BB sync
$BB poweroff -f
