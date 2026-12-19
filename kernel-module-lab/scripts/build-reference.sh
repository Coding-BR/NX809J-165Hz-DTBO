#!/usr/bin/env bash
# Run in the existing reference builder with /work mounted read-only.
set -euo pipefail
src=/work/nx-port/kernel_platform/common
reference=/work/build-61238
out=/tmp/nx809j-reference-build
module=/tmp/nx809j-observer
result=/out/reference
test -f "$src/Makefile"
test -f "$reference/Module.symvers"
test -f /lab/kmod/nx809j_display_observer.c
test ! -e "$out" && test ! -e "$module" && test ! -e "$result"
mkdir -p "$out" "$module" "$result"
cp -a --reflink=auto "$reference/." "$out/"
cp /lab/kmod/Makefile /lab/kmod/nx809j_display_observer.c "$module/"
export PATH="/work/toolchains/clang/bin:$PATH"
make -C "$src" O="$out" M="$module" ARCH=arm64 LLVM=1 modules 2>&1 | tee "$result/build.log"
cp "$module/nx809j_display_observer.ko" "$result/nx809j_display_observer.reference.ko"
cp "$out/Module.symvers" "$result/reference.Module.symvers"
{
  echo "Status: reference-only, not validated for device loading"
  printf "Reference release: "; cat "$out/include/config/kernel.release"
  clang --version | head -n 1
  sha256sum "$result/nx809j_display_observer.reference.ko"
} > "$result/build-info.txt"
cat "$result/build-info.txt"
