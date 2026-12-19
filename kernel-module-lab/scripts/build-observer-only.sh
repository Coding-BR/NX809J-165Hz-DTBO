#!/usr/bin/env bash
# Rebuild the observer against an existing isolated OP15r symbol build.
set -euo pipefail
name=${1:?Informe o experimento}
revision=${2:?Informe a revisão}
[[ "$name" =~ ^[a-z0-9][a-z0-9-]{0,50}$ ]] || exit 2
[[ "$revision" =~ ^[a-z0-9][a-z0-9-]{0,30}$ ]] || exit 2
root="/work/experiments/$name"
src="$root/kernel_platform/common"
out="$root/build-stable"
mod="$root/observer-$revision"
result="/out/$name-observer-$revision"
test -s "$out/Module.symvers" && test -f "$out/scripts/module.lds"
test ! -e "$mod" && test ! -e "$result"
grep -Eq '^0xe976b219[[:space:]]+module_layout[[:space:]]' "$out/Module.symvers"
mkdir -p "$mod" "$result"
export PATH="/work/trees/clang/bin:/reference/toolchains/rust/bin:/reference/toolchains/bindgen/bin:$PATH"
export LD_LIBRARY_PATH="/work/trees/clang/lib:/reference/toolchains/rust/lib:${LD_LIBRARY_PATH:-}"
export LIBCLANG_PATH=/work/trees/clang/lib
export RUSTC=/reference/toolchains/rust/bin/rustc BINDGEN=/reference/toolchains/bindgen/bin/bindgen
export ARCH=arm64 SUBARCH=arm64 LLVM=1 LLVM_IAS=1 KBUILD_GENDWARFKSYMS_STABLE=1
export KBUILD_BUILD_USER=OnePlus KBUILD_BUILD_HOST=ubuntu-build KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP="Mon Nov 9 15:51:26 UTC 2026"
export KCFLAGS="-mcpu=oryon-1 -O2 -Wno-error -pipe -D__ANDROID_COMMON_KERNEL__"
export KCPPFLAGS="-DCONFIG_OPTIMIZE_INLINING"
clang --version | head -1 | tee "$result/clang.txt"
grep -q b718bcaf8c198c82f3021447d943401e3ab5bd54 "$result/clang.txt"
cp /lab/kmod/Makefile /lab/kmod/nx809j_display_observer.c "$mod/"
if ! make -C "$src" O="$out" M="$mod" -j${JOBS:-12} modules > "$result/build.log" 2>&1; then
  tail -n 80 "$result/build.log"
  exit 1
fi
cp "$mod/nx809j_display_observer.ko" "$result/nx809j_display_observer.ko"
cp "$out/vmlinux.symvers" "$result/vmlinux.symvers"
sha256sum "$result/nx809j_display_observer.ko" | tee "$result/observer.sha256"
echo "Observador compilado offline."
