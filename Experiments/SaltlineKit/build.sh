#!/bin/zsh
# Builds SaltlineKit.framework (iOS arm64): SALTLINE, the real 3D driving game, with its game files inside the framework
# (../SaltlineGame/game -> SaltlineKit.framework/SaltlineGame). The Telegram picture player is kept in Sources-telegram.
# Output: build/SaltlineKit.framework (unsigned; add_to_hallow.py signs it inside the app).
set -e
HERE=${0:A:h}; OUT=$HERE/build; rm -rf $OUT; mkdir -p $OUT/SaltlineKit.framework
SDK=$(xcrun --sdk iphoneos --show-sdk-path)
GAME=${HERE:h}/SaltlineGame/game
[[ -f $GAME/index.html && -f $GAME/car.json && -f $GAME/vendor/three.module.min.js ]] || { echo "game files missing in $GAME"; exit 1 }
TARGET=arm64-apple-ios17.0
INSTALL=@executable_path/Frameworks/SaltlineKit.framework/SaltlineKit
xcrun --sdk iphoneos clang -target $TARGET -isysroot $SDK -O2 -c $HERE/Sources/Boot.c -o $OUT/Boot.o
xcrun --sdk iphoneos swiftc -target $TARGET -sdk $SDK -O -swift-version 5 -module-name SaltlineKit -parse-as-library \
  -emit-library -o $OUT/SaltlineKit.framework/SaltlineKit \
  $HERE/Sources/*.swift $OUT/Boot.o \
  -Xlinker -install_name -Xlinker $INSTALL \
  -Xlinker -exported_symbol -Xlinker _saltline_start -Xlinker -dead_strip
cat > $OUT/SaltlineKit.framework/Info.plist <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleExecutable</key><string>SaltlineKit</string>
  <key>CFBundleIdentifier</key><string>local.HaloCubeNode.SaltlineKit</string>
  <key>CFBundleName</key><string>SaltlineKit</string>
  <key>CFBundlePackageType</key><string>FMWK</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundleVersion</key><string>1</string>
  <key>CFBundleSupportedPlatforms</key><array><string>iPhoneOS</string></array>
  <key>MinimumOSVersion</key><string>17.0</string>
</dict></plist>
EOF
plutil -convert binary1 $OUT/SaltlineKit.framework/Info.plist
rsync -a --exclude .DS_Store $GAME/ $OUT/SaltlineKit.framework/SaltlineGame/
ls -la $OUT/SaltlineKit.framework
