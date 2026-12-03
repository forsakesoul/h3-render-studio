#!/bin/bash
# Build an app from the tracked connector and prebuilt web client for one release.
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
repo=$(git -C "$src" rev-parse --show-toplevel)
ref=${1:?Pass a release tag or commit}
out=${2:?Pass a new ZIP path}
[[ "$out" = /* ]] || out="$PWD/$out"
[[ ! -e "$out" ]]
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
git -C "$repo" archive "$ref" agent.py demo.py worker.py workflow.py promo.py template.json templates web LICENSE THIRD_PARTY_NOTICES.md config.example.json | tar -xf - -C "$stage"
(cd "$stage/web" && npm ci --silent && npm run build)
app="$stage/H3 Studio Launcher.app"
osacompile -o "$app" "$src/launcher.applescript"
res="$app/Contents/Resources"
cp "$stage"/{agent.py,demo.py,worker.py,workflow.py,promo.py,template.json,config.example.json,LICENSE,THIRD_PARTY_NOTICES.md} "$res/"
cp "$src/runtime.zsh" "$res/"
cp -R "$stage/templates" "$res/"
mkdir "$res/web"
cp -R "$stage/web/dist" "$res/web/"
plist="$app/Contents/Info.plist"
version=$(git -C "$repo" describe --tags --exact-match "$ref" 2>/dev/null || true)
if [[ "$version" =~ ^v([0-9]+\.[0-9]+\.[0-9]+)$ ]]; then
  /usr/libexec/PlistBuddy -c "Add :CFBundleShortVersionString string ${BASH_REMATCH[1]}" "$plist"
fi
/usr/libexec/PlistBuddy -c 'Add :CFBundleIdentifier string com.forsakesoul.h3studio.launcher' \
  -c 'Add :CFBundleURLTypes array' -c 'Add :CFBundleURLTypes:0 dict' \
  -c 'Add :CFBundleURLTypes:0:CFBundleURLName string H3Studio' \
  -c 'Add :CFBundleURLTypes:0:CFBundleURLSchemes array' \
  -c 'Add :CFBundleURLTypes:0:CFBundleURLSchemes:0 string h3studio' "$plist"
if [ -n "${SIGN_IDENTITY:-}" ]; then
  codesign --force --options runtime --timestamp --sign "$SIGN_IDENTITY" "$app"
else
  codesign --force --sign - "$app"
fi
codesign --verify --strict "$app"
if [ -n "${NOTARY_PROFILE:-}" ]; then
  : "${SIGN_IDENTITY:?Developer ID required for notarization}"
  ditto -c -k --keepParent "$app" "$stage/notary.zip"
  xcrun notarytool submit "$stage/notary.zip" --keychain-profile "$NOTARY_PROFILE" --wait
  xcrun stapler staple "$app"
  spctl --assess --type execute "$app"
fi
ditto -c -k --keepParent "$app" "$out"
