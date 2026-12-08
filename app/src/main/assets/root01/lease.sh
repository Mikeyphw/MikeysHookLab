#!/system/bin/sh
# Fixed root-only operations. No environment, path, command or user arguments from packs.
PATH=/system/bin
export PATH
umask 077
MODULE=/data/adb/modules/hooklab-root01
STATE=/data/adb/hooklab-root01
RUNTIME=/dev/hooklab-root01
BOOT=/proc/sys/kernel/random/boot_id
UPTIME=/proc/uptime
CMD=/system/bin/cmd
AM=/system/bin/am
TOY=/system/bin/toybox
say() { printf '%s\n' "$1"; }
refuse() { say "$1"; exit 1; }
owner_dir() {
    [ -d "$1" ] && [ ! -L "$1" ] && [ "$($TOY stat -c '%u:%a' "$1" 2>/dev/null)" = '0:700' ]
}
regular() { [ -f "$1" ] && [ ! -L "$1" ] && [ "$($TOY stat -c '%u:%a' "$1" 2>/dev/null)" = '0:600' ]; }
[ "$($TOY id -u)" = 0 ] || refuse NOT_ROOT
trusted_dir() {
    [ -d "$1" ] && [ ! -L "$1" ] || return 1
    meta=$($TOY stat -c '%u:%a' "$1" 2>/dev/null) || return 1
    case "$meta" in 0:*) mode=${meta#0:};; *) return 1;; esac
    case "$mode" in ''|*[!0-7]*) return 1;; esac
    [ "$((0$mode & 022))" = 0 ]
}
if ! trusted_dir /data/adb || ! trusted_dir /data/adb/modules; then refuse UNSUPPORTED; fi
trusted_dir "$MODULE" || refuse HELPER_UNAVAILABLE
if [ ! -e "$STATE" ] && [ ! -L "$STATE" ]; then
    $TOY mkdir -m 700 "$STATE" || refuse STORAGE_ERROR
    $TOY chmod 00700 "$STATE" || refuse STORAGE_ERROR
fi
owner_dir "$STATE" || refuse STORAGE_ERROR
if [ ! -e "$RUNTIME" ] && [ ! -L "$RUNTIME" ]; then
    $TOY mkdir -m 700 "$RUNTIME" || refuse STORAGE_ERROR
    $TOY chmod 00700 "$RUNTIME" || refuse STORAGE_ERROR
fi
owner_dir "$RUNTIME" || refuse STORAGE_ERROR
for f in journal cooldown result; do
    if [ -e "$STATE/$f" ] || [ -L "$STATE/$f" ]; then regular "$STATE/$f" || refuse STORAGE_ERROR; fi
done
for f in lock watch.lock heartbeat; do
    if [ -e "$RUNTIME/$f" ] || [ -L "$RUNTIME/$f" ]; then regular "$RUNTIME/$f" || refuse STORAGE_ERROR; fi
done
read -r boot < "$BOOT" || refuse UNSUPPORTED
valid_boot() { [ "${#1}" = 36 ] && case "$1" in *[!0-9a-f-]*) false;; *) true;; esac; }
valid_boot "$boot" || refuse UNSUPPORTED
number() { case "$1" in ''|*[!0-9]*|0[0-9]*) return 1;; esac; [ "${#1}" -le 10 ]; }
now() { read -r raw rest < "$UPTIME" || return 1; clock=${raw%%.*}; number "$clock"; }
now || refuse UNSUPPORTED
# The persistent intent must reach storage before the Location change.
write_atomic() {
    dest=$1; shift
    tmp=$($TOY mktemp "${dest%/*}/.record.XXXXXXXX") || return 1
    if ! printf '%s\n' "$*" > "$tmp" || ! $TOY chmod 600 "$tmp" || ! $TOY mv -f "$tmp" "$dest"; then
        $TOY rm -f "$tmp"; return 1
    fi
}
sync_record() { $TOY timeout -k 1 6 $TOY sync >/dev/null 2>&1; }
read_location() {
    location=$($TOY timeout -k 1 4 "$CMD" location is-location-enabled --user 0 2>/dev/null) || return 1
    case "$location" in true|false) return 0;; *) return 1;; esac
}
change_location() {
    case "$1" in true|false) ;; *) return 1;; esac
    $TOY timeout -k 1 4 "$CMD" location set-location-enabled "$1" --user 0 >/dev/null 2>&1
}
current_owner() { [ "$($TOY timeout -k 1 4 "$AM" get-current-user 2>/dev/null)" = 0 ]; }
module_enabled() { [ ! -e "$MODULE/disable" ] && [ ! -e "$MODULE/remove" ] && [ ! -L "$MODULE/disable" ] && [ ! -L "$MODULE/remove" ]; }
read_journal() {
    [ -e "$STATE/journal" ] || return 2
    regular "$STATE/journal" || return 1
    read -r lease_boot deadline phase extra < "$STATE/journal" || return 1
    valid_boot "$lease_boot" && number "$deadline" && [ -z "$extra" ] || return 1
    case "$phase" in PREPARED|PENDING|OWNED) return 0;; *) return 1;; esac
}
finish() {
    # The reason survives a client/process restart; never claim success from a shell exit alone.
    write_atomic "$STATE/result" "$1" || return 1
    $TOY rm -f "$STATE/journal" && sync_record
}
ensure_off() {
    read_location || { say RECOVERY_REQUIRED; return 1; }
    if [ "$location" = true ]; then
        change_location false || :
        read_location && [ "$location" = false ] || { say RECOVERY_REQUIRED; return 1; }
    fi
    return 0
}
restore() {
    ensure_off || return 1
    finish RESTORED || { say RECOVERY_REQUIRED; return 1; }
    say RESTORED
}
# An uncertain enable can complete after the caller loses its reply. Keep the
# durable PENDING journal through its deadline and never treat OFF as override.
restore_pending() {
    ensure_off || return 1
    say RECOVERY_REQUIRED
    return 1
}
# Each watchdog iteration and client operation uses the same kernel-released advisory lock.
lock() { exec 9>>"$RUNTIME/lock"; $TOY flock -n 9; }
unlock() { exec 9>&-; }
watch_healthy() {
    regular "$RUNTIME/heartbeat" && read -r hb_boot hb_pid hb_time extra < "$RUNTIME/heartbeat" || return 1
    now && [ "$hb_boot" = "$boot" ] && number "$hb_pid" && number "$hb_time" && [ -z "$extra" ] || return 1
    [ "$hb_pid" -gt 1 ] && [ "$clock" -ge "$hb_time" ] && [ "$((clock-hb_time))" -le 12 ] || return 1
    kill -0 "$hb_pid" 2>/dev/null || return 1
    # PID alone could be recycled. A live watchdog also owns this second lock.
    (exec 7>>"$RUNTIME/watch.lock"; if $TOY flock -n 7; then exit 1; else exit 0; fi)
}
last_result() {
    if regular "$STATE/result"; then
        read -r result extra < "$STATE/result" || return 1
        case "$result" in RESTORED|MANUAL_OFF|START_FAILED) [ -z "$extra" ] && say "$result" && return 0;; esac
    fi
    say IDLE
}
tick() {
    read_journal; j=$?
    case "$j" in 2) return 0;; 1) say JOURNAL_INVALID; return 1;; esac
    now || { say RECOVERY_REQUIRED; return 1; }
    # PREPARED is durable intent only; no Location write has been attempted.
    if [ "$phase" = PREPARED ]; then
        finish START_FAILED || { say RECOVERY_REQUIRED; return 1; }
        say START_FAILED; return 0
    fi
    if [ "$lease_boot" != "$boot" ] || [ "$clock" -ge "$deadline" ] || ! module_enabled; then restore; return $?; fi
    if [ "$phase" = PENDING ]; then restore_pending; return $?; fi
    # A user-observed OFF transition relinquishes ownership rather than turning it back on.
    if ! read_location; then say RECOVERY_REQUIRED; return 1; fi
    if [ "$location" = false ]; then
        if finish MANUAL_OFF; then say MANUAL_OFF; return 0; fi
        say RECOVERY_REQUIRED; return 1
    fi
    if ! current_owner; then restore; return $?; fi
    return 0
}
acquire() {
    duration=$1
    case "$duration" in 30|60|120|180|300) ;; *) refuse INVALID_REQUEST;; esac
    module_enabled || refuse HELPER_DISABLED
    watch_healthy || refuse WATCHDOG_UNAVAILABLE
    current_owner || refuse USER_MISMATCH
    read_journal; j=$?
    case "$j" in 0) refuse LEASE_BUSY;; 1) refuse JOURNAL_INVALID;; esac
    read_location || refuse LOCATION_UNAVAILABLE
    [ "$location" = false ] || { say MANUAL_ON; return 0; }
    now || refuse UNSUPPORTED
    if regular "$STATE/cooldown"; then
        read -r cd_boot until extra < "$STATE/cooldown" || refuse JOURNAL_INVALID
        valid_boot "$cd_boot" && number "$until" && [ -z "$extra" ] || refuse JOURNAL_INVALID
        if [ "$cd_boot" = "$boot" ] && [ "$clock" -lt "$until" ]; then refuse COOLDOWN; fi
    fi
    deadline=$((clock+duration))
    write_atomic "$STATE/cooldown" "$boot" "$((clock+900))" || refuse STORAGE_ERROR
    write_atomic "$STATE/journal" "$boot" "$deadline" PREPARED || refuse STORAGE_ERROR
    if ! sync_record; then
        finish START_FAILED || :
        refuse STORAGE_ERROR
    fi
    # PREPARED recovery never changes Location. PENDING denotes that an enable
    # may have been submitted, and must be committed before the actual write.
    if ! module_enabled || ! current_owner || ! read_location || ! watch_healthy || ! now || [ "$clock" -ge "$deadline" ]; then
        finish START_FAILED || refuse RECOVERY_REQUIRED; refuse START_FAILED
    fi
    if [ "$location" = true ]; then finish START_FAILED || refuse RECOVERY_REQUIRED; say MANUAL_ON; return 0; fi
    if ! write_atomic "$STATE/journal" "$boot" "$deadline" PENDING || ! sync_record; then
        finish START_FAILED || refuse RECOVERY_REQUIRED; refuse STORAGE_ERROR
    fi
    # Recheck after the last potentially slow durable write. In particular, a
    # disable/user switch occurring while preparing must prevent a new enable.
    if ! module_enabled || ! current_owner || ! read_location || ! watch_healthy || ! now || [ "$clock" -ge "$deadline" ]; then
        finish START_FAILED || refuse RECOVERY_REQUIRED; refuse START_FAILED
    fi
    if [ "$location" = true ]; then finish START_FAILED || refuse RECOVERY_REQUIRED; say MANUAL_ON; return 0; fi
    if ! change_location true; then refuse RECOVERY_REQUIRED; fi
    if ! read_location || [ "$location" != true ]; then refuse RECOVERY_REQUIRED; fi
    if ! write_atomic "$STATE/journal" "$boot" "$deadline" OWNED || ! sync_record; then
        # Do not claim an active lease without committed ownership and readback.
        restore_pending; return 1
    fi
    # A manual OFF during the durable OWNED write is not an active lease.
    # Re-read after sync, then recheck the deadline after the potentially slow call.
    if ! read_location; then refuse RECOVERY_REQUIRED; fi
    if [ "$location" = false ]; then
        finish MANUAL_OFF || refuse RECOVERY_REQUIRED; say MANUAL_OFF; return 0
    fi
    if ! module_enabled || ! current_owner || ! watch_healthy || ! now || [ "$clock" -ge "$deadline" ]; then restore; return $?; fi
    say LEASE_ACTIVE
}
status() {
    read_journal; j=$?
    case "$j" in
        0) if [ "$phase" = OWNED ] && [ "$lease_boot" = "$boot" ] && module_enabled && current_owner && read_location && [ "$location" = true ] && watch_healthy && now && [ "$clock" -lt "$deadline" ]; then say LEASE_ACTIVE; else say RECOVERY_REQUIRED; fi;;
        1) say JOURNAL_INVALID;;
        2) if ! module_enabled; then say HELPER_DISABLED; elif ! watch_healthy; then say WATCHDOG_UNAVAILABLE; elif ! read_location; then say LOCATION_UNAVAILABLE; elif [ "$location" = true ]; then say MANUAL_ON; else last_result; fi;;
    esac
}
case "${1:-}" in
    watch)
        [ "$#" = 1 ] || refuse INVALID_REQUEST
        exec 8>>"$RUNTIME/watch.lock"; $TOY flock -n 8 || exit 0
        while :; do
            if lock; then
                tick >/dev/null 2>&1 || :
                if ! now || ! write_atomic "$RUNTIME/heartbeat" "$boot" "$$" "$clock"; then unlock; exit 1; fi
                if ! module_enabled && [ ! -e "$STATE/journal" ]; then unlock; exit 0; fi
                unlock
            else unlock; fi
            if [ -e "$STATE/journal" ]; then $TOY sleep 1; else $TOY sleep 3; fi
        done;;
    status|release|recover)
        [ "$#" = 1 ] || refuse INVALID_REQUEST
        lock || refuse BUSY
        if [ "$1" = status ]; then status; else
            read_journal; j=$?
            case "$j" in
                0) if [ "$phase" = PREPARED ]; then
                       if finish START_FAILED; then say START_FAILED; else refuse RECOVERY_REQUIRED; fi
                   elif [ "$phase" = PENDING ] && [ "$lease_boot" = "$boot" ] && now && [ "$clock" -lt "$deadline" ]; then
                       restore_pending
                   else restore; fi;;
                1) refuse JOURNAL_INVALID;; 2) say IDLE;;
            esac
        fi;;
    acquire) [ "$#" = 2 ] || refuse INVALID_REQUEST; lock || refuse BUSY; acquire "$2";;
    *) refuse INVALID_REQUEST;;
esac
