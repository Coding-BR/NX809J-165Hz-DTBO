#!/usr/bin/env bash
# Run only in the isolated reference container. Never loads a kernel module.
set -euo pipefail
src=/work/nx-port/kernel_platform/common
out=/tmp/nx809j-target-config-build
result=/out/target-abi
test -f /lab/evidence/private/running-kernel.config
test ! -e "$out" && test ! -e "$result"
mkdir -p "$out" "$result"
cp /lab/evidence/private/running-kernel.config "$out/.config"
export PATH="/work/toolchains/clang/bin:$PATH"
make_args=(-C "$src" O="$out" ARCH=arm64 LLVM=1)
make "${make_args[@]}" olddefconfig > "$result/prepare.log" 2>&1
make "${make_args[@]}" modules_prepare >> "$result/prepare.log" 2>&1
make "${make_args[@]}" kernel/module/version.o >> "$result/prepare.log" 2>&1
grep '^#SYMVER module_layout ' "$out/kernel/module/.version.o.cmd" | tee "$result/module-layout.txt"
"$src/scripts/diffconfig" /lab/evidence/private/running-kernel.config "$out/.config" > "$result/config-diff.txt"
echo "Configurações divergentes: $(wc -l < "$result/config-diff.txt")"
echo "Kernel preparado para comparação. Nenhum módulo foi carregado."
