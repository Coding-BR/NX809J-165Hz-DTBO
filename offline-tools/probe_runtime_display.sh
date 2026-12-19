#!/system/bin/sh
# Diagnóstico somente leitura. Execute com sh no Android ou no Termux.
printf '%s\n' 'NX809J - diagnóstico de display (somente leitura)'
printf 'Kernel: '
uname -r 2>/dev/null || true
printf 'UID: '
id -u 2>/dev/null || true

printf '\n%s\n' 'Modos anunciados pelo DRM'
found=0
for path in /sys/class/drm/card*-DSI-*/modes; do
    [ -f "$path" ] || continue
    found=1
    printf '%s\n' "$path"
    cat "$path" 2>/dev/null || printf '%s\n' 'Sem permissão para leitura'
done
[ "$found" -eq 1 ] || printf '%s\n' 'Nenhum conector DSI legível encontrado'

printf '\n%s\n' 'Modo ativo informado pelo SurfaceFlinger'
if command -v dumpsys >/dev/null 2>&1; then
    dumpsys SurfaceFlinger 2>/dev/null | grep 'activeMode=' | head -n 3 || true
else
    printf '%s\n' 'dumpsys indisponível neste ambiente'
fi
printf '%s\n' 'A leitura pode exigir root no Termux.'

printf '\n%s\n' 'Suporte a overlays de device tree'
if [ -r /proc/config.gz ] && command -v zcat >/dev/null 2>&1; then
    zcat /proc/config.gz 2>/dev/null | grep -E '^(CONFIG_OF_OVERLAY=|# CONFIG_OF_OVERLAY is not set)' || true
else
    printf '%s\n' 'Configuração do kernel indisponível neste ambiente'
fi

printf '\n%s\n' 'Interface de comandos diretos do painel'
for path in /sys/reg_debug/dwrite /sys/reg_debug/dwritelp; do
    [ -e "$path" ] && printf '%s\n' "$path"
done
printf '%s\n' 'Nenhum comando foi enviado ao painel e nenhuma configuração foi alterada.'
