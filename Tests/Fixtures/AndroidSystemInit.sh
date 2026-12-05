#!/bin/busybox sh
# Initial ramdisk bootstrap for the isolated Android VM, never the host OS.
set -eu
export PATH=/bin
BB=/bin/busybox
fail() { echo "HALLOW_ANDROID_BOOTSTRAP_FAILED: $*"; $BB poweroff -f; exit 1; }
echo HALLOW_ANDROID_BOOTSTRAP_ENTERED
$BB mount -t proc proc /proc
$BB mount -t sysfs sysfs /sys
$BB mount -t tmpfs tmpfs /dev
$BB mknod /dev/console c 5 1
$BB mknod /dev/null c 1 3
# Supply real scheduling controllers before Redroid unshares CLONE_NEWCGROUP.
if [ -f /hallow-cgroups.sh ]; then
    $BB sh /hallow-cgroups.sh || fail "initial cgroup hierarchies"
fi
# Compare CPU semantics before the Android framework can obscure a failure.
# This executable and all its memory remain inside the isolated guest.
if [ -x /hallow-cpu-check ]; then
    /hallow-cpu-check || fail "ARM64 CPU/ABI diagnostic"
fi
modules="virtio_pci_modern_dev virtio_pci_legacy_dev virtio_pci virtio_blk"
if [ -f /hallow-kernel-modules ]; then modules=$($BB cat /hallow-kernel-modules); fi
for module in $modules; do
    $BB insmod "/modules/$module.ko" || fail "module $module"
done
$BB mdev -s
# Read the emulated hardware RTC. This is the current host time, never a
# synthetic activation date or a change to the phone's own clock.
if [ -e /dev/rtc0 ]; then
    $BB hwclock -s -u -f /dev/rtc0 || fail "hardware clock"
fi
if [ -x /hallow-kernel-capabilities ]; then
    /hallow-kernel-capabilities || fail "kernel filesystem/Binder capabilities"
fi
$BB mount -t ext4 /dev/vda /android || fail "Android system disk"
$BB mount -t ext4 /dev/vdb /android/data || fail "Android data disk"
if [ -f /hallow-shared-display ]; then
    $BB mkdir -p /android/hallow/display
    $BB mount -t 9p -o trans=virtio,version=9p2000.L,msize=262144 hallowDisplay /android/hallow/display || fail "local display share"
    [ "$($BB cat /android/hallow/display/host-ready)" = hallow-local-display-v1 ] || fail "display share identity"
    $BB cp /hallow-frame-report.sh /android/hallow/frame-report.sh
    $BB chmod 0755 /android/hallow/frame-report.sh
    echo HALLOW_ANDROID_DISPLAY_SHARE_MOUNTED
fi
# Winlator's original APK contains ARM64 libraries only. The optional isolated
# profile uses Android's normal 64-bit-only zygote configuration. Keep exact
# original property files so an older dual-ABI diagnostic remains reversible.
for property in system/build.prop vendor/build.prop vendor/odm/etc/build.prop \
    vendor/odm/build.prop system/product/build.prop system/product/etc/build.prop \
    system/system_ext/build.prop system/system_ext/etc/build.prop product/build.prop \
    product/etc/build.prop odm/build.prop odm/etc/build.prop \
    system_ext/build.prop system_ext/etc/build.prop; do
    file="/android/$property"
    [ -f "$file" ] || continue
    if [ -f /hallow-zygote64.rc ]; then
        [ -f "$file.hallow-dual-abi" ] || $BB cp -p "$file" "$file.hallow-dual-abi"
        $BB sed -i \
            -e 's/^\(ro\..*product\.cpu\.abilist\)=.*/\1=arm64-v8a/' \
            -e 's/^\(ro\..*product\.cpu\.abilist32\)=.*/\1=/' \
            -e 's/^ro\.zygote=.*/ro.zygote=zygote64/' "$file"
    elif [ -f "$file.hallow-dual-abi" ]; then
        $BB cp -p "$file.hallow-dual-abi" "$file"
    fi
done
if [ -f /hallow-zygote64.rc ]; then
    $BB cp /hallow-zygote64.rc /android/system/etc/init/hw/init.zygote64.rc
    $BB chmod 0644 /android/system/etc/init/hw/init.zygote64.rc
    echo HALLOW_ANDROID_ABI_PROFILE_ARM64_ONLY
fi
$BB cp /hallow-diagnostics.rc /android/system/etc/init/hallow-diagnostics.rc
if [ -f /hallow-virtual-hardware.xml ]; then
    $BB cp /hallow-virtual-hardware.xml /android/system/etc/permissions/hallow-virtual-hardware.xml
    $BB chmod 0644 /android/system/etc/permissions/hallow-virtual-hardware.xml
    echo HALLOW_ANDROID_ABSENT_RADIOS_DECLARED
fi
if [ -f /hallow-boot-report.sh ]; then
    $BB cp /hallow-boot-report.sh /android/hallow/boot-report.sh
    $BB chmod 0755 /android/hallow/boot-report.sh
fi
if [ -f /hallow-boot-progress.sh ]; then
    $BB cp /hallow-boot-progress.sh /android/hallow/boot-progress.sh
    $BB chmod 0755 /android/hallow/boot-progress.sh
fi
# Keep the existing ext4 property backing for comparison with the earlier
# GKI (which lacked tmpfs xattrs). These are ephemeral guest-runtime files,
# not user/game data; the new kernel's tmpfs is checked independently.
$BB rm -rf /android/data/hallow-properties
$BB mkdir -p /android/data/hallow-properties /dev/__properties__
$BB chmod 0711 /android/data/hallow-properties
$BB mount -o bind /android/data/hallow-properties /dev/__properties__ || fail "property backing"
for name in dev proc sys; do
    $BB mount -o move "/$name" "/android/$name" || fail "move $name"
done
echo HALLOW_ANDROID_INIT_EXECUTING
gpu_mode=guest
if [ -f /hallow-host-graphics ]; then
    gpu_mode=host
    echo HALLOW_ANDROID_GRAPHICS_VIRGL_METAL_REQUESTED
fi
exec $BB switch_root /android /init qemu=1 androidboot.hardware=redroid \
    androidboot.redroid_width=1280 androidboot.redroid_height=720 \
    androidboot.redroid_fps=30 "androidboot.redroid_gpu_mode=$gpu_mode" \
    androidboot.use_memfd=true androidboot.redroid_net_ndns=0
