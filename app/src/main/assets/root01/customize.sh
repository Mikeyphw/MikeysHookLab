#!/system/bin/sh
# No Location mutations at install time; root-manager standard permission setup only.
if [ -e /data/adb/hooklab-root01/journal ] || [ -L /data/adb/hooklab-root01/journal ]; then
    abort "End and verify the existing HookLab Location lease before installing or updating."
fi
set_perm "$MODPATH/lease.sh" 0 0 0700
set_perm "$MODPATH/service.sh" 0 0 0700
set_perm "$MODPATH/uninstall.sh" 0 0 0700
