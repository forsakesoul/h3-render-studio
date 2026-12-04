#!/bin/zsh
set -eu
umask 077
cd "${0:A:h}"
support="$HOME/Library/Application Support/H3 Studio"
prefix="$support/runtime"
export PYTHONDONTWRITEBYTECODE=1
export PATH="$prefix/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
typeset -a packages missing

check_tools() {
  packages=()
  missing=()
  # Avoid invoking Apple's Python stub, which opens the developer tools installer.
  py=$(command -v python3 || true)
  if [[ -z $py ]] || { [[ $py == /usr/bin/python3 ]] && ! xcode-select -p &>/dev/null; } ||
      ! "$py" -c 'import sys; from PIL import Image; assert sys.version_info >= (3,9)' &>/dev/null; then
    packages+=('python=3.12' pillow)
    missing+=('Python + Pillow')
  fi
  if ! node -e 'process.exit(Number(process.versions.node.split(".")[0]) < 22 ? 1 : 0)' &>/dev/null ||
      ! npx --version &>/dev/null; then
    packages+=('nodejs=22')
    missing+=('Node.js 22+ / npx')
  fi
  if ! ffprobe -version &>/dev/null || ! ffmpeg -hide_banner -h encoder=libx264 2>&1 | grep -q 'Encoder libx264'; then
    packages+=('ffmpeg=*=gpl*')
    missing+=('FFmpeg / ffprobe / H.264')
  fi
}


# The setup page is a local file, so it works before the web app or connector exists.
# It is rewritten while `install` runs; the browser shows it and refreshes every two seconds.
render_setup_page() {
  local state=${1:-running} log=${2} page=${3} title detail
  case $state in
    running) title='正在安装所需组件…'; detail='安装完成后此页会显示结果。可以关闭此页，安装会在后台继续。';;
    0) title='组件安装完成'; detail='可以关闭此页，回到 H3 Studio Launcher 继续。';;
    *) title='组件安装未完成'; detail='请查看下方日志，或打开 ~/Library/Logs/H3 Studio/setup.log。';;
  esac
  {
    print -r -- '<!doctype html><html lang="zh"><head><meta charset="utf-8">'
    if [[ $state == running ]]; then print -r -- '<meta http-equiv="refresh" content="2">'; fi
    print -r -- '<title>H3 Studio · 安装组件</title>'
    print -r -- '<style>body{margin:24px;background:#101820;color:#d8dde5;font:13px/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif}h1{font-size:19px;margin:0 0 6px}p{color:#9aa1ad;margin:0 0 16px}pre{background:#0b1118;border:1px solid #26303c;border-radius:10px;padding:14px;white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.5 "SF Mono",Menlo,monospace;color:#cfd6df}code{color:#8be04e}</style></head><body>'
    print -r -- "<h1>$title</h1><p>$detail</p>"
    print -r -- "<p>日志：<code>~/Library/Logs/H3 Studio/setup.log</code></p><pre>"
    tail -n 200 "$log" 2>/dev/null | /usr/bin/perl -pe 's/\e\[[0-9;]*[A-Za-z]//g; s/\r/\n/g' | /usr/bin/sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g' -e 's/>/\&gt;/g'
    print -r -- '</pre><script>addEventListener("load",()=>{scrollTo(0,document.body.scrollHeight);console.log(document.querySelector("pre").textContent)})</script></body></html>'
  } > "$page.tmp" 2>/dev/null && mv "$page.tmp" "$page" 2>/dev/null
}

case "${1:-}" in
  check) check_tools; print -rn -- "${(j:, :)missing}";;
  install)
    log="$HOME/Library/Logs/H3 Studio/setup.log"
    page="$HOME/Library/Logs/H3 Studio/setup.html"
    mkdir -p "$support" "${log:h}"
    print -r -- "H3 Studio 组件安装 · $(date '+%Y-%m-%d %H:%M:%S')" >"$log"
    /usr/bin/lockf -t 0 "$support/setup.lock" /bin/zsh "$0" prepare >>"$log" 2>&1 &
    child=$!
    render_setup_page running "$log" "$page" || true
    /usr/bin/open "$page" >/dev/null 2>&1 || true
    while kill -0 "$child" 2>/dev/null; do
      sleep 2
      render_setup_page running "$log" "$page" || true
    done
    code=0
    wait "$child" || code=$?
    render_setup_page "$code" "$log" "$page" || true
    exit "$code";;
  prepare)
    check_tools
    (( ${#missing} )) || exit 0
    case $(uname -m) in
      arm64) platform=osx-arm64; digest=bd5b8d3f151c3ad2d92f0fb918806543d713c7f67895c020db4041097a7f004d;;
      x86_64) platform=osx-64; digest=49c2375bc7553287404f3e348494f3dc7f7987bcd99fe996d2099a654b384b95;;
      *) exit 1;;
    esac
    scratch=$(mktemp -d)
    trap 'rm -rf "$scratch"' EXIT
    print -r -- "==> 正在下载安装器…"
    curl --fail --silent --show-error --location --retry 2 --connect-timeout 20 --max-time 300 \
      "https://conda.anaconda.org/conda-forge/$platform/micromamba-2.3.3-0.tar.bz2" -o "$scratch/pkg"
    print -r -- "$digest  $scratch/pkg" | shasum -a 256 -c -
    tar -xjf "$scratch/pkg" -C "$scratch" bin/micromamba
    action=create
    [[ ! -f "$prefix/conda-meta/history" ]] || action=install
    print -r -- "==> 正在安装组件（可能需要几分钟）…"
    MAMBA_ROOT_PREFIX="$support/packages" "$scratch/bin/micromamba" "$action" --no-rc -y -p "$prefix" -c conda-forge "${packages[@]}"
    rehash
    print -r -- "==> 正在检查安装结果…"
    check_tools
    (( ${#missing} == 0 ));;
  demo) check_tools; (( ${#missing} == 0 )); exec "$py" demo.py;;
  launch)
    [[ ${2:-} =~ '^[0-9a-f]{32}$' ]] || exit 2
    check_tools
    (( ${#missing} == 0 ))
    exec "$py" agent.py http://127.0.0.1:18766 --no-open --approve-launch "$2";;
  *) exit 2;;
esac
