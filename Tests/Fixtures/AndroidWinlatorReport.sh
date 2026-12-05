#!/system/bin/sh
# Runs only inside the owned Android guest after its boot-completed property.
mark() {
    read -r uptime idle < /proc/uptime
    echo "$* uptime=$uptime" > /dev/console
    echo "$* uptime=$uptime" >> /data/local/tmp/hallow-launch-stages.log
}
if [ "$(getprop sys.boot_completed)" != 1 ]; then
    echo HALLOW_ANDROID_BOOT_NOT_COMPLETED > /dev/console
    exit 1
fi
mark HALLOW_ANDROID_BOOT_COMPLETED
getprop ro.build.version.release > /dev/console
# This seal describes the pinned original APK already verified when preparing
# the guest disk. Reuse its successful installation on subsequent guest boots.
seal=ea5c81bf0e5b90a6b9ccb8007121ab6738c8646a5a60b341ce0ac2b33f1d100a
receipt=/data/local/tmp/hallow-winlator-installed.sha256
# pm itself can wait for Android's package/permission services. Preserve the
# last entered operation separately from an empty redirected command log.
mark HALLOW_WINLATOR_PACKAGE_LOOKUP_BEGIN
if [ "$(cat "$receipt" 2>/dev/null)" = "$seal" ] &&
   pm path com.winlator 2>/dev/null | grep -q '^package:'; then
    mark HALLOW_WINLATOR_APK_REUSED
elif pm path com.winlator 2>/dev/null |
     grep -qx 'package:/system/app/HallowWinlator/HallowWinlator.apk'; then
    # This read-only diagnostic system image was prepared with the original
    # byte-sealed APK and its native libraries. Android assigns the ordinary
    # app its own UID; it is not placed under priv-app or platform-signed.
    mark HALLOW_WINLATOR_APK_PREINSTALLED
    echo "$seal" > "$receipt"
else
    mark HALLOW_WINLATOR_APK_INSTALL_BEGIN
    if pm install -r /hallow/Winlator.apk > /data/local/tmp/hallow-install.log 2>&1; then
    echo HALLOW_WINLATOR_APK_INSTALLED > /dev/console
    echo "$seal" > "$receipt"
    else
    echo HALLOW_WINLATOR_APK_INSTALL_FAILED > /dev/console
    cat /data/local/tmp/hallow-install.log > /dev/console
    exit 1
    fi
fi
# These are Winlator's two declared runtime permissions, confined to the
# virtual Android disk. Grant them through Android's package manager so an
# invisible permission dialog cannot block its normal rootfs installer.
for permission in READ_EXTERNAL_STORAGE WRITE_EXTERNAL_STORAGE; do
    mark HALLOW_WINLATOR_PERMISSION_BEGIN "android.permission.$permission"
    if ! pm grant --user 0 com.winlator "android.permission.$permission" > /data/local/tmp/hallow-permission.log 2>&1; then
        echo HALLOW_WINLATOR_PERMISSION_FAILED > /dev/console
        cat /data/local/tmp/hallow-permission.log > /dev/console
        exit 1
    fi
    mark HALLOW_WINLATOR_PERMISSION_GRANTED "android.permission.$permission"
done
mark HALLOW_WINLATOR_ACTIVITY_BEGIN
if am start -W -n com.winlator/com.winlator.MainActivity > /data/local/tmp/hallow-activity.log 2>&1; then
    mark HALLOW_WINLATOR_ACTIVITY_REQUESTED
    sleep 5
    pid=$(pidof com.winlator)
    if [ -n "$pid" ]; then
        echo "HALLOW_WINLATOR_PROCESS_OBSERVED pid=$pid" > /dev/console
    else
        echo HALLOW_WINLATOR_PROCESS_NOT_RUNNING > /dev/console
    fi
else
    echo HALLOW_WINLATOR_ACTIVITY_FAILED > /dev/console
    cat /data/local/tmp/hallow-activity.log > /dev/console
    exit 1
fi
