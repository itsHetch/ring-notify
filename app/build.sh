#!/bin/bash
# Tests and builds the app. Touches neither phone nor ring.
set -e; cd "$(dirname "$0")"
SDK=${ANDROID_HOME:-~/opt/android-sdk}; BT=$SDK/build-tools/34.0.0; J=$SDK/platforms/android-35/android.jar; K=${SIGNING:-../signing}
if [ ! -f $K/key.jks ]; then (umask 077; openssl rand -hex 16 > $K/pass; keytool -genkeypair -keystore $K/key.jks -storepass:file $K/pass -alias ring -keyalg RSA -keysize 2048 -validity 10000 -dname CN=RingNotify 2>/dev/null); fi
rm -rf build; mkdir -p build/c build/t
javac -d build/t src/com/ringnotify/{Packets,Letters,Update,Patch}.java test/PacketsTest.java; java -cp build/t com.ringnotify.PacketsTest build/writes.txt | tee build/packets.txt
$BT/aapt2 link -A assets -I $J --manifest AndroidManifest.xml -o build/u.apk
javac -nowarn -source 11 -target 11 -cp $J -d build/c src/com/ringnotify/*.java 2>&1 | grep -v '^\(warning\|Note\)' || true
$SDK/build-tools/35.0.0/d8 --min-api 26 --lib $J --output build $(find build/c -name '*.class')
(cd build && zip -qj u.apk classes.dex); $BT/zipalign -f 4 build/u.apk build/a.apk
$BT/apksigner sign --ks $K/key.jks --ks-pass file:$K/pass --out build/ring-notify-1.0.apk build/a.apk
$BT/apksigner verify build/ring-notify-1.0.apk; $BT/aapt2 dump badging build/ring-notify-1.0.apk | head -1; ls -l build/*1.0.apk; echo BUILD OK
