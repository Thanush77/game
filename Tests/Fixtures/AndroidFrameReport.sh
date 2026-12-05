#!/system/bin/sh
# Diagnostic-only real SurfaceFlinger capture. Local shared filesystem only;
# this low-rate observer is not a gameplay streaming/FPS implementation.
directory=/hallow/display
[ -d "$directory" ] || exit 0
[ "$(cat "$directory/host-ready" 2>/dev/null)" = hallow-local-display-v1 ] || exit 1
echo hallow-local-display-v1 > "$directory/guest-ready"
echo HALLOW_ANDROID_DISPLAY_SHARE_READY > /dev/console
sample=0
while [ "$sample" -lt 60 ]; do
    sample=$((sample+1))
    if timeout -s KILL 20 /system/bin/screencap "$directory/frame.partial" 2> "$directory/capture-error.txt"; then
        if mv "$directory/frame.partial" "$directory/frame.raw"; then
            echo "HALLOW_ANDROID_FRAME_CAPTURED sample=$sample" > /dev/console
        fi
    fi
    sleep 15
done
