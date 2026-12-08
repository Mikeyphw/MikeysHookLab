#!/system/bin/sh
# Attempt recovery before module removal; the root-owned journal is retained on failure.
MODDIR=${0%/*}
attempt=0
while [ "$attempt" -lt 10 ]; do
    result=$(/system/bin/sh "$MODDIR/lease.sh" recover)
    case "$result" in IDLE|RESTORED|START_FAILED) exit 0;; BUSY) /system/bin/toybox sleep 1;; *) break;; esac
    attempt=$((attempt+1))
done
/system/bin/log -t HookLabRoot01 'Recovery uncertain; inspect Android Location settings; journal retained.'
exit 1
