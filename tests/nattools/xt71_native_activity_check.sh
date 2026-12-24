#!/usr/bin/env bash
# XT71: real NativeActivity table installation and callback state machine.
set -u
cd "$(dirname "$0")/../.." || exit 2
FID=${FID:-release/fid.exe}
"$FID" run tests/nattools/xt71_native_activity_unit.fd || exit 1
# These are source/driver wiring assertions, not substitutes for the unit.
grep -q '@export' stdlib/android_ndk.fd || exit 1
grep -q 'pub fn ANativeActivity_onCreate' stdlib/android_ndk.fd || exit 1
grep -q 'ndk_c_dlsym(0, name)' stdlib/android_ndk.fd || exit 1
grep -q 'ndk_c_window_lock' stdlib/android_ndk.fd || exit 1
grep -q 'ndk_c_looper_poll_once' stdlib/android_ndk.fd || exit 1
echo "xt71 focused check passed (NDK linker/device execution not run)"
