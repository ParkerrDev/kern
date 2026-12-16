#!/bin/sh
# Private build and install orchestrator for packaging/Makefile.
set -efu
umask 077
export LC_ALL=C

fail() {
    printf 'metal package: %s\n' "$*" >&2
    exit 1
}

action=$1
case "$action" in verify|install|fetch|lock) ;; *) fail 'invalid action' ;; esac
test "$(uname -sm)" = 'Linux x86_64' || fail 'requires a Linux x86-64 build host'
case "$SOLVER" in ''|0|1) ;; *) fail 'SOLVER must be 0 or 1' ;; esac
if test -z "$CACHE"; then CACHE=$PWD/build/package-cache; fi
if test -z "$PREFIX"; then PREFIX=$HOME/.local/metallang; fi

temp=$(mktemp -d)
stage=
cleanup() {
    if test -n "$stage" && test -d "$stage"; then find "$stage" -depth -delete; fi
    find "$temp" -depth -delete
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
temp=$(realpath -- "$temp")
tree=$temp/tree
mkdir "$tree" "$temp/home"
manifest=packaging/manifest
lock=packaging/kern.lock

# The path list is declarative. Even lock refresh rejects traversal, new
# unlisted assembly inputs, duplicate lines and symlinked sources.
check_manifest() {
    awk '
    $1=="package" && NF==3 && $2=="metal-lang" && $3~/^[0-9]+[.][0-9]+[.][0-9]+$/ {pkg++; next}
    $0=="host linux-x86_64" {host++; next}
    $0=="target linux-x86_64" {x86++; next}
    $0=="target wasm32" {wasm++; next}
    $0=="target linux-aarch64" {arm++; next}
    $0=="generated build/arm-templates.bin" {gen++; next}
    $1=="tool" && NF==3 && $2~/^(make|as|ld|readelf|objcopy|clang|sha256sum)$/ &&
        $3~/^[0-9]+[.][0-9]+$/ && !seen[$2]++ {tools++; next}
    $1=="source" && NF==2 && $0=="source " $2 &&
        $2~/^(Makefile|synthesis\/((aero|breed|cli|data|encoding|evolve|graph|instrument|lab|learn|legacy|loft|optimize|policy|shape|solver|telemetry)[.]py|(cut|design|engine|legacy|shape|trace|variation|vector)[.]kn)|packaging\/(Makefile|manifest|package.sh|NOTICE.z3)|(src|native\/(aarch64|task|fmt|locate|net))\/[a-zA-Z0-9_-]+[.](inc|s))$/ {next}
    $1=="wheel" && NF==3 && $2~/^z3_solver-[0-9.]+-py3-none-manylinux_2_27_x86_64[.]whl$/ &&
        $3~/^[a-f0-9]+$/ && length($3)==64 {wheel++; name=$2; next}
    $1=="url" && NF==2 && $2~/^https:\/\/files[.]pythonhosted[.]org\/packages\/[a-f0-9/]+\/[a-z0-9._-]+$/ {
        url++; split($2,parts,"/"); file=parts[length(parts)]; next
    }
    $1=="member" && NF==3 && $2~/^z3_solver-[0-9.]+[.]data\/data\/bin\/z3$/ &&
        $3~/^[a-f0-9]+$/ && length($3)==64 {member++; next}
    {bad=1}
    END {if (bad || pkg!=1 || host!=1 || x86!=1 || arm!=1 || wasm!=1 || gen!=1 || tools!=7 ||
             wheel!=1 || url!=1 || member!=1 || name!=file) exit 1}
    ' "$manifest" || fail 'malformed package manifest'
    awk '$1=="source" {print $2}' "$manifest" > "$temp/files"
    for dir in packaging src synthesis native native/aarch64 native/fmt native/locate native/task native/net; do
        test -d "$dir" && test ! -L "$dir" || fail "invalid input directory $dir"
    done
    find src native/aarch64 native/fmt native/locate native/task native/net \
        -maxdepth 1 \( -name '*.s' -o -name '*.inc' \) -print0 > "$temp/catalog"
    printf '%s\000' Makefile packaging/Makefile packaging/package.sh \
        packaging/manifest packaging/NOTICE.z3 synthesis/aero.py synthesis/breed.py synthesis/cli.py synthesis/cut.kn \
        synthesis/data.py synthesis/design.kn synthesis/encoding.py synthesis/engine.kn \
        synthesis/evolve.py synthesis/graph.py synthesis/instrument.py synthesis/lab.py \
        synthesis/learn.py synthesis/legacy.kn synthesis/legacy.py synthesis/loft.py synthesis/optimize.py \
        synthesis/policy.py synthesis/shape.kn synthesis/shape.py synthesis/solver.py synthesis/telemetry.py synthesis/trace.kn \
        synthesis/variation.kn synthesis/vector.kn >> "$temp/catalog"
    sort -z "$temp/catalog" > "$temp/catalog.sorted"
    tr '\n' '\000' < "$temp/files" > "$temp/list"
    cmp -s "$temp/list" "$temp/catalog.sorted" || fail 'assembly catalog differs from manifest'
    while IFS= read -r file; do
        test -f "$file" && test ! -L "$file" || fail "invalid input $file"
        cp --parents -- "$file" "$tree"
    done < "$temp/files"
    # Hash the exact private copy that the build will consume.
    (cd "$tree" && xargs -0 sha256sum -- < "$temp/list") > "$temp/source.sha256"
}

check_lock() {
    test -f "$lock" && test ! -L "$lock" || fail 'missing or linked lockfile'
    cp -- "$lock" "$temp/kern.lock"
    actual=$(sha256sum "$temp/kern.lock" | cut -d' ' -f1)
    printf '%s  %s\n' "$actual" "$lock" > "$temp/kern.lock.sha256"
    cmp -s "$temp/kern.lock.sha256" "$lock.sha256" || fail 'lockfile digest mismatch'
    if test -n "$LOCK_SHA256" && test "$LOCK_SHA256" != "$actual"; then
        fail 'external lockfile digest mismatch'
    fi
    sed '$d' "$temp/kern.lock" > "$temp/expected"
    if ! cmp -s "$temp/expected" "$temp/source.sha256"; then
        diff -u "$temp/expected" "$temp/source.sha256" >&2 || :
        fail 'source digest mismatch, review changes before explicitly refreshing the lock'
    fi
}

check_tools() {
    awk '$1=="tool" {print $2, $3}' "$tree/$manifest" > "$temp/versions"
    while read -r tool minimum; do
        command -v "$tool" > /dev/null || fail "missing $tool"
        "$tool" --version > "$temp/version"
        awk -v want="$minimum" -v tool="$tool" '
        NR==1 {
            if (tool=="clang" ? !/clang version/ : !/GNU/) exit 1
            if (!match($0,/[0-9]+[.][0-9]+/)) exit 1
            split(substr($0,RSTART,RLENGTH),v,"[.]"); split(want,m,"[.]")
            if (v[1]+0<m[1]+0 || (v[1]+0==m[1]+0 && v[2]+0<m[2]+0)) exit 1
            print $0
        } END {if (!NR) exit 1}' "$temp/version" >> "$temp/tools" ||
            fail "need $tool $minimum or newer with the declared implementation"
        sha256sum "$(command -v "$tool")" >> "$temp/tools"
    done < "$temp/versions"
}

build() {
    env -i PATH="$PATH" HOME="$temp/home" LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=0 \
        make --no-print-directory -j1 -C "$tree" -f Makefile "$@"
}

check_manifest
if test "$action" != lock; then check_lock; fi
manifest_file=$tree/$manifest
wheel=$(awk '$1=="wheel" {print $2}' "$manifest_file")
wheel_hash=$(awk '$1=="wheel" {print $3}' "$manifest_file")
check_wheel() {
    printf '%s  %s\n' "$wheel_hash" "$1" | sha256sum --check --strict --status ||
        fail "wheel digest mismatch for $wheel"
}

# Only this explicit target has a download command. Never repair a corrupt
# cache entry automatically or execute anything from the archive.
if test "$action" = fetch; then
    mkdir -p -- "$CACHE"
    CACHE=$(realpath -- "$CACHE")
    if test -e "$CACHE/$wheel"; then
        test -f "$CACHE/$wheel" && test ! -L "$CACHE/$wheel" || fail 'invalid cache entry'
        cp -- "$CACHE/$wheel" "$temp/archive"
        check_wheel "$temp/archive"
    else
        url=$(awk '$1=="url" {print $2}' "$manifest_file")
        stage=$(mktemp -d "$CACHE/.fetch.XXXXXXXX")
        curl --disable --fail --silent --show-error --proto '=https' \
            --max-time 600 --output "$stage/archive" "$url"
        check_wheel "$stage/archive"
        chmod 0444 "$stage/archive"
        ln "$stage/archive" "$CACHE/$wheel"
    fi
    printf 'Verified %s\n' "$CACHE/$wheel"
    exit 0
fi

check_tools
build build/arm-templates.bin || fail 'cannot create the AArch64 template with this Clang and binutils'
(cd "$tree" && sha256sum build/arm-templates.bin) > "$temp/generated.sha256"
cat "$temp/source.sha256" "$temp/generated.sha256" > "$temp/candidate"

if test "$action" = lock; then
    test -z "$LOCK_SHA256" || fail 'cannot refresh a pinned external lock'
    stage=$(mktemp -d packaging/.refresh.XXXXXXXX)
    cp "$temp/candidate" "$stage/kern.lock"
    digest=$(sha256sum "$stage/kern.lock" | cut -d' ' -f1)
    printf '%s  %s\n' "$digest" "$lock" > "$stage/kern.lock.sha256"
    chmod 0444 "$stage/kern.lock" "$stage/kern.lock.sha256"
    mv -fT "$stage/kern.lock" "$lock"
    mv -fT "$stage/kern.lock.sha256" "$lock.sha256"
    cat "$lock.sha256"
    exit 0
fi

if ! cmp -s "$temp/kern.lock" "$temp/candidate"; then
    printf 'Expected: ' >&2
    tail -1 "$temp/kern.lock" >&2
    printf 'Produced: ' >&2
    cat "$temp/generated.sha256" >&2
    objcopy --version | head -1 >&2
    clang --version >&2
    fail 'AArch64 template digest mismatch. Check Clang and objcopy versions. Refusing to embed changed bytes.'
fi

if test "$SOLVER" = 1; then
    test -f "$CACHE/$wheel" && test ! -L "$CACHE/$wheel" ||
        fail "missing local $wheel. Run the explicit fetch target first."
    cp -- "$CACHE/$wheel" "$temp/archive"
    check_wheel "$temp/archive"
    member=$(awk '$1=="member" {print $2}' "$manifest_file")
    executable_hash=$(awk '$1=="member" {print $3}' "$manifest_file")
    env -i PATH="$PATH" unzip -p "$temp/archive" "$member" > "$temp/z3"
    printf '%s  %s\n' "$executable_hash" "$temp/z3" | sha256sum --check --strict --status ||
        fail 'Z3 executable digest mismatch'
fi

if test "$action" = verify; then
    printf 'Verified package inputs for lock %s\n' "$actual"
    exit 0
fi

# The prefix belongs to one toolchain. Never merge it with unrelated
# executables, a stale private solver or a previous installation.
case "$PREFIX" in /*) ;; *) fail 'PREFIX must be an absolute path' ;; esac
test "$PREFIX" = "$(realpath -m -- "$PREFIX")" && test "$PREFIX" != / ||
    fail 'PREFIX must be a canonical non-root path without symlinks'
if test -e "$PREFIX"; then
    test -d "$PREFIX" && test -z "$(find "$PREFIX" -mindepth 1 -maxdepth 1 -print -quit)" ||
        fail 'use a new or empty PREFIX'
fi
parent=$(dirname -- "$PREFIX")
mkdir -p -- "$parent"
stage=$(mktemp -d "$parent/.metallang.XXXXXXXX")
mkdir -p "$stage/bin" "$stage/share/metallang"

build metallang metallang-cross build/metallangfmt build/metallang-locate
# Verify the complete input set once more before publishing. Installed
# binaries omit assembler debug paths containing the temporary directory.
(cd "$tree" && sha256sum --strict --check --status "$temp/kern.lock") ||
    fail 'source or generated input changed during build'
for file in metallang metallang-cross build/metallangfmt build/metallang-locate; do
    dest=$stage/bin/$(basename "$file")
    objcopy --strip-debug "$tree/$file" "$dest"
    chmod 0755 "$dest"
done
# Use hard links for the former tool names so every executable is in the receipt.
for tool in metallang metallang-cross metallangfmt metallang-locate; do
    ln "$stage/bin/$tool" "$stage/bin/metal${tool#metallang}"
    ln "$stage/bin/$tool" "$stage/bin/kern${tool#metallang}"
    ln "$stage/bin/$tool" "$stage/bin/slop${tool#metallang}"
done
ln -s metallang "$stage/share/kern"
ln -s metallang "$stage/share/slop"
install -D -m 0555 "$tree/synthesis/cli.py" "$stage/bin/synthesis/cli.py"
while IFS= read -r file; do
    case "$file" in
        synthesis/cli.py) ;;
        synthesis/*) install -m 0444 "$tree/$file" "$stage/bin/synthesis/" ;;
    esac
done < "$temp/files"
share=$stage/share/metallang
install -m 0444 "$tree/$manifest" "$temp/kern.lock" "$temp/kern.lock.sha256" "$temp/tools" "$share"
if test "$SOLVER" = 1; then
    install -D -m 0755 "$temp/z3" "$stage/bin/.venv/bin/z3"
    install -m 0444 "$tree/packaging/NOTICE.z3" "$share"
    "$stage/bin/.venv/bin/z3" -version
fi
(
    cd "$stage"
    find bin share -type f -print0 > "$temp/artifacts"
    sort -z "$temp/artifacts" > "$temp/inventory"
    xargs -0 sha256sum -- < "$temp/inventory" > share/metallang/artifacts.sha256
    sha256sum --check --strict --status share/metallang/artifacts.sha256
)
mv -T -- "$stage" "$PREFIX"
stage=
printf 'Installed Metal under %s\n' "$PREFIX"
