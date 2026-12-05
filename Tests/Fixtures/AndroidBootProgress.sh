#!/system/bin/sh
# Bounded observer inside the diagnostic guest, never the native iPhone.
# Read procfs using shell builtins; do not spawn a process for every thread.
sample=0
captured=:
maps_directory=/data/local/tmp/hallow-boot-observer
mkdir -p "$maps_directory"
# Record real guest scheduling facilities once. Missing controllers must not
# be confused with an emulated CPU/graphics failure or silently fabricated.
cat /proc/cgroups > "$maps_directory/cgroups.txt"
cat /proc/self/status > "$maps_directory/observer-status.txt"
cat /proc/mounts > "$maps_directory/mounts.txt"
while [ "$sample" -lt 36 ]; do
    sample=$((sample+1))
    read -r uptime idle < /proc/uptime
    echo "HALLOW_BOOT_SAMPLE_BEGIN $sample uptime=$uptime"
    echo "HALLOW_BOOT_PROPERTY completed=$(getprop sys.boot_completed) zygote=$(getprop init.svc.zygote)"
    while read -r key value unit; do
        case "$key" in MemAvailable:|MemFree:|SwapFree:) echo "HALLOW_MEMORY $key $value $unit";; esac
    done < /proc/meminfo
    for directory in /proc/[0-9]*; do
        read -r name < "$directory/comm" 2>/dev/null || continue
        case "$name" in main|system_server|zygote|zygote64|surfaceflinger|servicemanager|logd|cmd|installd|dex2oat*|com.winlator)
            read -r record < "$directory/stat" 2>/dev/null || continue
            echo "HALLOW_PROCESS $record"
            case "$name" in cmd|installd|dex2oat*|com.winlator)
                read -r runtime delay slices < "$directory/schedstat" 2>/dev/null &&
                    echo "HALLOW_COMMAND_SCHED pid=${directory##*/} name=$name runtime_ns=$runtime runqueue_ns=$delay slices=$slices"
                ;;
            esac
            case "$captured" in *":${directory##*/}:"*) ;;
                *)
                    captured="${captured}${directory##*/}:"
                    # Detailed mappings belong in an owned guest file. Sending
                    # thousands of lines through the emulated UART distorts
                    # the startup being measured and can conceal useful logs.
                    if cat "$directory/maps" > "$maps_directory/${directory##*/}.maps"; then
                        echo "HALLOW_MAPS_SAVED ${directory##*/} $name"
                    fi
                    ;;
            esac
            for task in "$directory"/task/[0-9]*; do
                read -r record < "$task/stat" 2>/dev/null || continue
                # Always retain the main thread; retain other R/D threads.
                case "$record" in *") R "*|*") D "*) ;;
                    *) [ "${task##*/}" = "${directory##*/}" ] || continue;;
                esac
                wait_channel=unknown
                read -r wait_channel < "$task/wchan" 2>/dev/null
                echo "HALLOW_THREAD wait=$wait_channel $record"
            done
            ;;
        esac
    done
    echo "HALLOW_BOOT_SAMPLE_END $sample"
    sleep 20
done
