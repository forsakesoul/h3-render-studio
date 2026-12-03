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
    set launcher to POSIX path of (path to resource "launch.command")
    if requestedURL is "h3studio://launch" or requestedURL is "h3studio://launch/" then
        do shell script "/usr/bin/open " & quoted form of launcher
        return
    end if
    set prefix to "h3studio://launch/"
    if requestedURL does not start with prefix then return
    if length of requestedURL is not (length of prefix) + 32 then return
    set nonce to text ((length of prefix) + 1) thru -1 of requestedURL
    do shell script "/bin/zsh -l " & quoted form of launcher & " --browser-launch " & quoted form of nonce & " </dev/null >/dev/null 2>&1 &"
end open location
APPLESCRIPT
# Resolve the script from the installation directory; the callback supplies only a quoted nonce.
ln -s "$PWD/打开工作台.command" "$app/Contents/Resources/launch.command"
plist="$app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Add :LSUIElement bool true' "$plist"
/usr/libexec/PlistBuddy -c 'Add :CFBundleIdentifier string com.forsakesoul.h3studio.launcher' "$plist"
/usr/libexec/PlistBuddy -c 'Add :CFBundleURLTypes array' -c 'Add :CFBundleURLTypes:0 dict' \
    -c 'Add :CFBundleURLTypes:0:CFBundleURLName string H3Studio' \
    -c 'Add :CFBundleURLTypes:0:CFBundleURLSchemes array' \
    -c 'Add :CFBundleURLTypes:0:CFBundleURLSchemes:0 string h3studio' "$plist"
codesign --force --sign - "$app"
if [[ -e "$destination" ]]; then
    existing=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$destination/Contents/Info.plist")
    [[ "$existing" == com.forsakesoul.h3studio.launcher ]] || { print -u2 '同名应用已存在，请检查安装位置。 / An app with the same name already exists. Check the install location.'; exit 1; }
    mv "$destination" "$stage/previous.app"
fi
if ! mv "$app" "$destination"; then
    [[ ! -d "$stage/previous.app" ]] || mv "$stage/previous.app" "$destination"
    exit 1
fi
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$destination"
print '已安装，现在可以在网页点击「启动本机工作台」。 / Installed. Choose Launch local studio on the start page.'
