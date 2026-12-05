#!/bin/busybox sh
# Linux guest bootstrap only. Redroid first-stage init unshares its cgroup
# namespace. Linux 5.15 can reuse existing v1 hierarchies there, but cannot
# create new ones. Create the exact Android13 hierarchies beforehand.
set -eu
BB=/bin/busybox
root=/dev/.hallow-cgroup-roots
for specification in blkio:blkio cpu:cpuctl cpuset:cpuset memory:memcg; do
    controller=${specification%%:*}
    # Keep bootstrap mounts at private paths. Android mounts these same
    # hierarchies at its own /dev paths after creating its namespace.
    directory=$root/${specification#*:}
    $BB mkdir -p "$directory"
    if [ "$controller" = cpuset ]; then
        $BB mount -t cpuset -o nodev,noexec,nosuid none "$directory"
    else
        $BB mount -t cgroup -o "nodev,noexec,nosuid,$controller" none "$directory"
    fi
done
# These must be real kernel controller files, never placeholder regular files.
[ -r "$root/cpuctl/cpu.shares" ]
[ -r "$root/cpuset/cpus" ]
[ -r "$root/cpuset/mems" ]
[ -r "$root/blkio/cgroup.procs" ]
[ -r "$root/memcg/memory.usage_in_bytes" ]
echo HALLOW_ANDROID_CGROUP_HIERARCHIES_CREATED
