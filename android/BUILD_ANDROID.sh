#!/bin/sh
set -eu

cd "$(dirname "$0")"
export JAVA_HOME="${JAVA_HOME:-/usr/lib/jvm/java-17-openjdk-amd64}"
export ANDROID_HOME="${ANDROID_HOME:-/opt/android-sdk}"

gradle -p . :app:assembleDebug
mkdir -p ../release
cp app/build/outputs/apk/debug/app-debug.apk ../release/JARVIS_AI_Studio_Android.apk
echo "APK: $(cd .. && pwd)/release/JARVIS_AI_Studio_Android.apk"
