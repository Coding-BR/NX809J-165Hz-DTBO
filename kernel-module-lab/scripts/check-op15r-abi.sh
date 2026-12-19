#!/usr/bin/env bash
# Configure and check the isolated OP15r tree. Never connects to Android.
set -euo pipefail
name=${1:?Informe o nome do experimento}
[[ "$name" =~ ^[a-z0-9][a-z0-9-]{0,50}$ ]] || exit 2
root="/work/experiments/$name"
src="$root/kernel_platform/common"
out="$root/build-restored"
result="/out/$name-restored"
test -f "$src/drivers/kernelsu/Kconfig"
test -f /lab/evidence/private/running-kernel.config
test ! -e "$out" && test ! -e "$result"
mkdir -p "$out" "$result"
export PATH="/work/trees/clang/bin:/reference/toolchains/rust/bin:/reference/toolchains/bindgen/bin:$PATH"
export LD_LIBRARY_PATH="/work/trees/clang/lib:/reference/toolchains/rust/lib:${LD_LIBRARY_PATH:-}"
export LIBCLANG_PATH=/work/trees/clang/lib
export RUSTC=/reference/toolchains/rust/bin/rustc
export BINDGEN=/reference/toolchains/bindgen/bin/bindgen
export ARCH=arm64 SUBARCH=arm64 LLVM=1 LLVM_IAS=1
export KBUILD_BUILD_USER=OnePlus KBUILD_BUILD_HOST=ubuntu-build KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP="Mon Nov 9 15:51:26 UTC 2026"
export KBUILD_BUILD_USER=OnePlus
export KCFLAGS="-mcpu=oryon-1 -O2 -Wno-error -pipe -D__ANDROID_COMMON_KERNEL__"
export KCPPFLAGS="-DCONFIG_OPTIMIZE_INLINING"
export CONFIG_FAKE_DISABLE="CONFIG_TCP_CONG_ADVANCED CONFIG_IP6_NF_NAT"
clang --version | head -1 | tee "$result/clang.txt"
grep -q b718bcaf8c198c82f3021447d943401e3ab5bd54 "$result/clang.txt"
cp /lab/evidence/private/running-kernel.config "$out/.config"
# O release Wild mascara estas opções em /proc/config.gz. O build as habilita.
"$src/scripts/config" --file "$out/.config" -e TCP_CONG_ADVANCED -e IP6_NF_NAT
make -C "$src" O="$out" olddefconfig 2>&1 | tee "$result/olddefconfig.log"
"$src/scripts/diffconfig" /lab/evidence/private/running-kernel.config "$out/.config" > "$result/config-diff.txt"
make -C "$src" O="$out" -j8 modules_prepare kernel/module/version.o 2>&1 | tee "$result/prepare.log"
grep '^#SYMVER module_layout ' "$out/kernel/module/.version.o.cmd" | tee "$result/module-layout.txt"
echo "Diferenças de configuração: $(wc -l < "$result/config-diff.txt")"
echo "Preparação concluída. O CRC ainda deve ser comparado ao aparelho."
