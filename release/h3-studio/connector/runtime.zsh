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

case "${1:-}" in
  check) check_tools; print -rn -- "${(j:, :)missing}";;
  install)
    mkdir -p "$support" "$HOME/Library/Logs/H3 Studio"
    exec /usr/bin/lockf -t 0 "$support/setup.lock" /bin/zsh "$0" prepare >"$HOME/Library/Logs/H3 Studio/setup.log" 2>&1;;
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
    curl --fail --silent --show-error --location --retry 2 --connect-timeout 20 --max-time 300 \
      "https://conda.anaconda.org/conda-forge/$platform/micromamba-2.3.3-0.tar.bz2" -o "$scratch/pkg"
    print -r -- "$digest  $scratch/pkg" | shasum -a 256 -c -
    tar -xjf "$scratch/pkg" -C "$scratch" bin/micromamba
    action=create
    [[ ! -f "$prefix/conda-meta/history" ]] || action=install
    MAMBA_ROOT_PREFIX="$support/packages" "$scratch/bin/micromamba" "$action" --no-rc -y -p "$prefix" -c conda-forge "${packages[@]}"
    rehash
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
