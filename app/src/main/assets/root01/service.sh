#!/system/bin/sh
# Installed and enabled explicitly by the device owner using the root manager.
# Boot recovery is part of watch's first iteration. Never acquire on boot.
MODDIR=${0%/*}
while [ -f "$MODDIR/lease.sh" ]; do
    /system/bin/sh "$MODDIR/lease.sh" watch
    rc=$?
    [ "$rc" != 0 ] || exit 0
    /system/bin/toybox sleep 3
done
