#!/usr/bin/env bash
# Build kernel symbol versions and a passive observer without loading anything.
set -euo pipefail
name=${1:?Informe o nome do experimento}
mode=${2:-}
[[ "$name" =~ ^[a-z0-9][a-z0-9-]{0,50}$ ]] || exit 2
[[ -z "$mode" || "$mode" == "--resume" ]] || exit 2
root="/work/experiments/$name"
src="$root/kernel_platform/common"
out="$root/build-stable"
result="/out/$name-stable"
test -f "$src/drivers/kernelsu/Kconfig"
test -f /lab/evidence/private/running-kernel.config
if [[ "$mode" == "--resume" ]]; then
  test -f "$out/.config" && test -d "$result"
  test ! -e "$result/nx809j_display_observer.op15r.ko"
else
  test ! -e "$out" && test ! -e "$result"
  mkdir -p "$out" "$result"
fi
mkdir -p "$root/observer"
export PATH="/work/trees/clang/bin:/reference/toolchains/rust/bin:/reference/toolchains/bindgen/bin:$PATH"
export LD_LIBRARY_PATH="/work/trees/clang/lib:/reference/toolchains/rust/lib:${LD_LIBRARY_PATH:-}"
export LIBCLANG_PATH=/work/trees/clang/lib
export RUSTC=/reference/toolchains/rust/bin/rustc BINDGEN=/reference/toolchains/bindgen/bin/bindgen
export ARCH=arm64 SUBARCH=arm64 LLVM=1 LLVM_IAS=1
export KBUILD_GENDWARFKSYMS_STABLE=1
export KBUILD_BUILD_USER=OnePlus KBUILD_BUILD_HOST=ubuntu-build KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP="Mon Nov 9 15:51:26 UTC 2026"
export KCFLAGS="-mcpu=oryon-1 -O2 -Wno-error -pipe -D__ANDROID_COMMON_KERNEL__"
export KCPPFLAGS="-DCONFIG_OPTIMIZE_INLINING"
export CONFIG_FAKE_DISABLE="CONFIG_TCP_CONG_ADVANCED CONFIG_IP6_NF_NAT"
clang --version | head -1 | tee "$result/clang.txt"
grep -q b718bcaf8c198c82f3021447d943401e3ab5bd54 "$result/clang.txt"
if [[ "$mode" != "--resume" ]]; then
  cp /lab/evidence/private/running-kernel.config "$out/.config"
  "$src/scripts/config" --file "$out/.config" -e TCP_CONG_ADVANCED -e IP6_NF_NAT
  make -C "$src" O="$out" olddefconfig > "$result/olddefconfig.log" 2>&1
  "$src/scripts/diffconfig" /lab/evidence/private/running-kernel.config "$out/.config" > "$result/config-diff.txt"
fi
echo "Gerando símbolos de ABI GKI. Consulte $result/modpost.log."
# modpost produces vmlinux.symvers without requiring the final BTF link.
if ! make -C "$src" O="$out" -j${JOBS:-12} modpost > "$result/modpost.log" 2>&1; then
  tail -n 80 "$result/modpost.log"
  exit 1
fi
test -s "$out/vmlinux.symvers"
grep -E '[[:space:]]module_layout[[:space:]]' "$out/vmlinux.symvers" | tee "$result/module-layout.txt"
grep -q '^0xe976b219[[:space:]]' "$result/module-layout.txt"
# External module linking also needs the generated scripts/module.lds.
if ! make -C "$src" O="$out" modules_prepare > "$result/modules-prepare.log" 2>&1; then
  tail -n 80 "$result/modules-prepare.log"
  exit 1
fi
cp "$out/vmlinux.symvers" "$out/Module.symvers"
cp /lab/kmod/Makefile /lab/kmod/nx809j_display_observer.c "$root/observer/"
if ! make -C "$src" O="$out" M="$root/observer" -j${JOBS:-12} modules > "$result/observer-build.log" 2>&1; then
  tail -n 80 "$result/observer-build.log"
  exit 1
fi
cp "$root/observer/nx809j_display_observer.ko" "$result/nx809j_display_observer.op15r.ko"
cp "$out/vmlinux.symvers" "$result/vmlinux.symvers"
sha256sum "$result/nx809j_display_observer.op15r.ko" | tee "$result/observer.sha256"
echo "Observador compilado. Verifique a ABI antes de qualquer teste no aparelho."
