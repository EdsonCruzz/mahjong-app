#!/usr/bin/env bash
# =====================================================================
#  Mahjong — Criador: Edson Cruz
#  Gera o APK assinado sem Gradle, usando as ferramentas do Android SDK:
#    aapt2, javac, d8 (ou dx), zipalign e apksigner.
#
#  Ubuntu/Debian:
#    sudo apt-get install aapt apksigner zipalign dalvik-exchange android-sdk-platform-23 openjdk-17-jdk
#  Para compilar com targetSdk 34 é usado o android.jar da API 34
#  (ANDROID_JAR_LINK), obtido do Android SDK ou do Robolectric android-all.
# =====================================================================
set -euo pipefail
cd "$(dirname "$0")"
ROOT=$(pwd)
OUT="$ROOT/build"
DIST="$ROOT/release"
APP=Mahjong-EdsonCruz
VERSION=$(sed -n 's/.*android:versionName="\([^"]*\)".*/\1/p' android/AndroidManifest.xml)

ANDROID_JAR_COMPILE=${ANDROID_JAR_COMPILE:-/usr/lib/android-sdk/platforms/android-23/android.jar}
ANDROID_JAR_LINK=${ANDROID_JAR_LINK:-}
if [ -z "$ANDROID_JAR_LINK" ]; then
  for c in "${ANDROID_HOME:-/nonexistent}/platforms/android-34/android.jar" "$HOME/.cache/mahjong/android-all-34.jar"; do
    [ -f "$c" ] && ANDROID_JAR_LINK=$c && break
  done
fi
if [ -z "$ANDROID_JAR_LINK" ]; then
  mkdir -p "$HOME/.cache/mahjong"
  echo ">> Baixando android-all (API 34) do Maven Central para o link de recursos..."
  curl -fSL -o "$HOME/.cache/mahjong/android-all-34.jar" \
    https://repo.maven.apache.org/maven2/org/robolectric/android-all/14-robolectric-10818077/android-all-14-robolectric-10818077.jar
  ANDROID_JAR_LINK="$HOME/.cache/mahjong/android-all-34.jar"
fi

KEYSTORE=${KEYSTORE:-$ROOT/keystore/mahjong-release.jks}
KS_PASS=${KS_PASS:-mahjong-edsoncruz}
KEY_ALIAS=${KEY_ALIAS:-mahjong}

rm -rf "$OUT"; mkdir -p "$OUT"/{compiled,gen,classes,apk/assets,dex} "$DIST"

echo ">> Copiando o jogo (www) para assets"
cp -r www "$OUT/apk/assets/www"

echo ">> aapt2 compile"
aapt2 compile --dir android/res -o "$OUT/compiled/res.zip"

echo ">> aapt2 link"
aapt2 link -o "$OUT/base.apk" -I "$ANDROID_JAR_LINK" \
  --manifest android/AndroidManifest.xml --java "$OUT/gen" \
  -A "$OUT/apk/assets" --min-sdk-version 21 --target-sdk-version 34 \
  --version-code 1 --version-name "$VERSION" "$OUT/compiled/res.zip"

echo ">> javac"
javac --release 8 -nowarn -encoding UTF-8 -cp "$ANDROID_JAR_COMPILE" -d "$OUT/classes" \
  $(find android/src "$OUT/gen" -name '*.java')

echo ">> dex"
if command -v d8 >/dev/null 2>&1; then
  d8 --min-api 21 --output "$OUT/dex" $(find "$OUT/classes" -name '*.class')
else
  dalvik-exchange --dex --min-sdk-version=21 --output="$OUT/dex/classes.dex" "$OUT/classes"
fi

echo ">> empacotando"
cp "$OUT/base.apk" "$OUT/unaligned.apk"
(cd "$OUT/dex" && zip -q -j "$OUT/unaligned.apk" classes.dex)
zipalign -f -p 4 "$OUT/unaligned.apk" "$OUT/aligned.apk"

if [ ! -f "$KEYSTORE" ]; then
  echo ">> Criando keystore de assinatura em $KEYSTORE"
  mkdir -p "$(dirname "$KEYSTORE")"
  keytool -genkeypair -keystore "$KEYSTORE" -storepass "$KS_PASS" -keypass "$KS_PASS" -alias "$KEY_ALIAS" \
    -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Edson Cruz, OU=Mahjong, O=Edson Cruz, C=BR"
fi

echo ">> apksigner"
apksigner sign --ks "$KEYSTORE" --ks-pass "pass:$KS_PASS" --ks-key-alias "$KEY_ALIAS" \
  --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled true \
  --out "$DIST/$APP.apk" "$OUT/aligned.apk"
apksigner verify --print-certs "$DIST/$APP.apk" | head -3
rm -f "$DIST"/*.idsig
ls -la "$DIST"
echo ">> APK pronto: release/$APP.apk"
