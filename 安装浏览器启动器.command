#!/bin/zsh
set -eu
cd "${0:a:h}"
apps="$HOME/Applications"
destination="$apps/H3 Studio Launcher.app"
mkdir -p "$apps"
stage=$(mktemp -d "$apps/.h3-launcher.XXXXXX")
trap 'rm -rf "$stage"' EXIT
app="$stage/H3 Studio Launcher.app"
osacompile -o "$app" <<'APPLESCRIPT'
on open location requestedURL
    if requestedURL is not "h3studio://launch" and requestedURL is not "h3studio://launch/" then return
    set launcher to POSIX path of (path to resource "launch.command")
    do shell script "/usr/bin/open " & quoted form of launcher
end open location
APPLESCRIPT
# The trusted local target is fixed during installation. URL parameters never reach the shell.
ln -s "$PWD/打开工作台.command" "$app/Contents/Resources/launch.command"
plist="$app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Add :CFBundleIdentifier string com.forsakesoul.h3studio.launcher' "$plist"
/usr/libexec/PlistBuddy -c 'Add :CFBundleURLTypes array' -c 'Add :CFBundleURLTypes:0 dict' \
    -c 'Add :CFBundleURLTypes:0:CFBundleURLName string H3Studio' \
    -c 'Add :CFBundleURLTypes:0:CFBundleURLSchemes array' \
    -c 'Add :CFBundleURLTypes:0:CFBundleURLSchemes:0 string h3studio' "$plist"
codesign --force --sign - "$app"
if [[ -e "$destination" ]]; then
    existing=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$destination/Contents/Info.plist")
    [[ "$existing" == com.forsakesoul.h3studio.launcher ]] || { print -u2 '同名应用已存在，请检查安装位置。'; exit 1; }
    mv "$destination" "$stage/previous.app"
fi
if ! mv "$app" "$destination"; then
    [[ ! -d "$stage/previous.app" ]] || mv "$stage/previous.app" "$destination"
    exit 1
fi
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$destination"
print '已安装，现在可以在网页点击「启动本机工作台」。'
