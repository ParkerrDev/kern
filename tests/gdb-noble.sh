#!/bin/bash
# Run the debug fixture without installing packages into the runner.
set -euo pipefail
case "$(uname -m)" in
    x86_64) arch=amd64; base=https://archive.ubuntu.com/ubuntu ;;
    aarch64) arch=arm64; base=https://ports.ubuntu.com/ubuntu-ports ;;
    *) exit 2 ;;
esac
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
mkdir "$work/packages" "$work/bin"
while read -r target hash path; do
    if [[ "$target" != "$arch" ]]; then continue; fi
    blob=$work/packages/${path##*/}
    if [[ -n ${GDB_CACHE:-} ]]; then
        cp "$GDB_CACHE/${path##*/}" "$blob"
    else
        curl --proto '=https' --max-time 45 --retry 2 -fsS "$base/$path" -o "$blob"
    fi
    printf '%s  %s\n' "$hash" "$blob" | sha256sum --check --status
    case "$(ar t "$blob" | grep '^data\.tar\.')" in
        data.tar.zst) ar p "$blob" data.tar.zst | tar --zstd -xf - -C "$work" ;;
        data.tar.xz) ar p "$blob" data.tar.xz | tar -xJf - -C "$work" ;;
        *) exit 2 ;;
    esac
done <tests/gdb-noble.lock
cat >"$work/bin/gdb" <<'WRAPPER'
#!/bin/sh
set -eu
home=${0%/bin/gdb}/usr
export LD_LIBRARY_PATH="$home/lib/$(uname -m)-linux-gnu"
export PYTHONHOME="$home"
export PYTHONNOUSERSITE=1
exec "$home/bin/gdb" "$@"
WRAPPER
chmod 700 "$work/bin/gdb"
PATH="$work/bin:$PATH" python3 -B tests/debugger.py "$(uname -m)" "$1" --run
