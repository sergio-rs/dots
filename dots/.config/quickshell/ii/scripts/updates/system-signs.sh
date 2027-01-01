#!/bin/bash
# What the system itself says an upgrade left to do, for services/SystemUpdates.qml: read afresh each time, with no root
# and nothing remembered. One a line, its parts between tabs:
#
#   kernel RUNNING             the running kernel's modules have gone from the disk
#   nvidia LOADED INSTALLED    the NVIDIA driver loaded isn't the one installed
#   pacnew PATH                a settings file pacman left beside the user's own
#
# Both of the first two end only with a restart. Nothing else is said to need one: systemd starts itself again as it is
# upgraded, and a program that still has an old library open works, and takes the new one when it is next opened.
# Usage: system-signs.sh [ROOT], another root for the tests
set -u
root=${1:-}

modules=$root/usr/lib/modules
running=$(uname -r)
# Only where another kernel is there: a container has none at all
if [[ ! -d $modules/$running/kernel ]] && compgen -G "$modules/*/kernel" > /dev/null; then
    printf 'kernel\t%s\n' "$running"
fi

if [[ -r $root/sys/module/nvidia/version ]]; then
    read -r loaded < "$root/sys/module/nvidia/version"
    if [[ ! -e $root/usr/lib/libGLX_nvidia.so.$loaded ]]; then
        for library in "$root"/usr/lib/libGLX_nvidia.so.*.*; do
            [[ -e $library ]] && printf 'nvidia\t%s\t%s\n' "$loaded" "${library##*libGLX_nvidia.so.}"
        done
    fi
fi

# A folder that can't be read is passed over
find "$root/etc" -name '*.pacnew' -type f -printf 'pacnew\t/etc/%P\n' 2> /dev/null | sort
exit 0
