#!/usr/bin/env bash
# Compile-check the pinned display source in an isolated offline sandbox.
set -euo pipefail
name=${1:?Informe a revisão do experimento}
[[ "$name" =~ ^[a-z0-9][a-z0-9-]{0,30}$ ]] || exit 2
sandbox="/work/experiments/redmagic-display-$name"
result="/out/redmagic-display-$name"
src=/work/experiments/op15r-v2/kernel_platform/common
out=/work/experiments/op15r-v2/build-stable
test -s /reference-source.tar
reference=${DISPLAY_REFERENCE_LOCK:-display-reference-lock.json}
case "$reference" in display-reference-lock.json|oneplus-display-reference-lock.json) ;; *) exit 2 ;; esac
expected=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["archive_sha256"])' "/lab/$reference")
[[ "$expected" =~ ^[0-9a-f]{64}$ ]] || exit 2
echo "$expected  /reference-source.tar" | sha256sum -c -
test -s "$out/Module.symvers" && test -f "$out/scripts/module.lds"
test ! -e "$sandbox" && test ! -e "$result"
mkdir -p "$sandbox" "$result"
tar -xf /reference-source.tar -C "$sandbox"
base="$sandbox/vendor/qcom/opensource"
display="$base/display-drivers"
secure="$base/securemsm-kernel"
test -f "$display/msm/Kbuild" && test -f "$secure/smmu-proxy/linux/qti-smmu-proxy.h"
# Replace empty compatibility headers only in the isolated source copy.
headers="$sandbox/kernel_platform/common/include"
for header in linux/ipc_logging.h linux/soc/qcom/panel_event_notifier.h soc/qcom/crm.h; do
  test ! -s "$display/include/$header" || exit 1
  test -s "$headers/$header"
  mkdir -p "$(dirname "$display/include/$header")"
  cp "$headers/$header" "$display/include/$header"
done
test ! -s "$display/include/qcom_sync_file.h"
cp "$base/mm-drivers/sync_fence/include/qcom_sync_file.h" "$display/include/qcom_sync_file.h"
# The reference Kbuild forces synthetic declarations that conflict with real headers.
if grep -q -- '-include display_stubs.h' "$display/msm/Kbuild"; then
  sed -i 's/-include display_stubs.h//g' "$display/msm/Kbuild"
elif [[ "$reference" == display-reference-lock.json ]]; then
  echo "Declarações sintéticas esperadas não encontradas" >&2
  exit 1
fi
export PATH="/work/trees/clang/bin:/reference/toolchains/rust/bin:/reference/toolchains/bindgen/bin:$PATH"
export LD_LIBRARY_PATH="/work/trees/clang/lib:/reference/toolchains/rust/lib:${LD_LIBRARY_PATH:-}"
export LIBCLANG_PATH=/work/trees/clang/lib
export RUSTC=/reference/toolchains/rust/bin/rustc BINDGEN=/reference/toolchains/bindgen/bin/bindgen
export ARCH=arm64 SUBARCH=arm64 LLVM=1 LLVM_IAS=1 KBUILD_GENDWARFKSYMS_STABLE=1
export KBUILD_BUILD_USER=OnePlus KBUILD_BUILD_HOST=ubuntu-build KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP="Mon Nov 9 15:51:26 UTC 2026"
export KCFLAGS="-mcpu=oryon-1 -O2 -Wno-error -pipe -D__ANDROID_COMMON_KERNEL__ -include $display/config/gki_sundispconf.h -I$sandbox/kernel_platform/common/include -I$secure/smmu-proxy -I$secure/smmu-proxy/include -I$secure/smmu-proxy/include/uapi"
if [[ "$reference" == oneplus-display-reference-lock.json ]]; then
  export KCFLAGS="$KCFLAGS -I$headers/soc/qcom"
fi
export KCPPFLAGS="-DCONFIG_OPTIMIZE_INLINING"
clang --version | head -1 > "$result/clang.txt"
mode=${2:-modules}
case "$mode" in
  modules) goals=(modules) ;;
  objects) goals=(msm/dsi/dsi_display.o msm/dsi/dsi_panel.o msm/dsi/dsi_ctrl.o msm/dsi/dsi_phy.o msm/dsi/dsi_drm.o msm/sde/sde_connector.o) ;;
  *) exit 2 ;;
esac
if ! make -C "$src" O="$out" M="$display" DISPLAY_ROOT="$display" \
    KERNEL_SRC="$src" KERNEL_ROOT="$src" CONFIG_DRM_MSM=m CONFIG_ARCH_SUN=y \
    -j${JOBS:-8} "${goals[@]}" > "$result/build.log" 2>&1; then
  tail -n 60 "$result/build.log"
  exit 1
fi
if [[ "$mode" == "modules" ]]; then
  find "$display" -name '*.ko' -type f -print > "$result/modules.txt"
else
  find "$display" -name '*.o' -type f -print > "$result/objects.txt"
fi
echo "Compilação concluída. Nenhum módulo foi carregado."
