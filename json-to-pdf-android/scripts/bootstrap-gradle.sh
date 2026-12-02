#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
base=https://raw.githubusercontent.com/gradle/gradle/v8.9.0
jar=gradle/wrapper/gradle-wrapper.jar
expected=498495120a03b9a6ab5d155f5de3c8f0d986a449153702fb80fc80e134484f17
curl --fail --location --retry 2 "$base/gradle/wrapper/gradle-wrapper.jar" -o "$jar.download"
actual=$(shasum -a 256 "$jar.download" | cut -d ' ' -f 1)
if [ "$actual" != "$expected" ]; then rm -f "$jar.download"; echo 'Wrapper JAR checksum mismatch' >&2; exit 1; fi
mv "$jar.download" "$jar"
curl --fail --location "$base/gradlew" -o gradlew
curl --fail --location "$base/gradlew.bat" -o gradlew.bat
chmod +x gradlew
