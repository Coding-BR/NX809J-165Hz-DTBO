#!/system/bin/sh
# Diagnóstico do NX809J. --probe cria e remove um evento de rastreamento
# desativado. Não carrega módulos, não escreve em partições nem altera a tela.
set -u
case "${1:-}" in
  ""|--probe) ;;
  *) echo "Uso: sh check_ksu_feasibility.sh [--probe]"; exit 2 ;;
esac
echo "Kernel: $(uname -r)"
echo "UID: $(id -u)"
echo "SELinux: $(getenforce 2>/dev/null || echo indisponível)"
echo "Carregamento de módulos desativado: $(cat /proc/sys/kernel/modules_disabled 2>/dev/null || echo desconhecido)"
echo "Modos DSI:"
for path in /sys/class/drm/card*-DSI-*/modes; do
  [ -r "$path" ] && cat "$path"
done
echo "Configuração relevante:"
if [ -r /proc/config.gz ] && command -v zcat >/dev/null 2>&1; then
  zcat /proc/config.gz 2>/dev/null | grep -E '^(CONFIG_(MODULES|MODVERSIONS|MODULE_SIG|CFI_CLANG|KPROBES|KRETPROBES|KPROBE_EVENTS)=|# CONFIG_(MODULE_SIG_FORCE|OF_OVERLAY) is not set)' || true
fi
echo "Símbolos relevantes, quando disponíveis:"
if [ -r /proc/kallsyms ]; then
  awk '$3 ~ /^__ksymtab_(register_kprobe|unregister_kprobe|drm_mode_probed_add)$/ || $3 ~ /^(dsi_panel_get_mode_count|dsi_panel_get_mode|dsi_display_find_mode)$/ {print $2,$3,$4}' /proc/kallsyms
fi
[ "${1:-}" = "--probe" ] || exit 0
if [ "$(id -u)" != 0 ]; then
  echo "O teste opcional exige root."
  exit 1
fi
trace=/sys/kernel/tracing
event=nx809j165_check_$$
created=0
cleanup() {
  if [ "$created" = 1 ]; then
    if printf '%s\n' "-:$event" >> "$trace/kprobe_events"; then
      created=0
      echo "Evento temporário removido."
    else
      echo "Falha ao remover o evento $event." >&2
      return 1
    fi
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
if [ ! -e "$trace/kprobe_events" ] || [ -e "$trace/events/kprobes/$event" ]; then
  echo "Interface indisponível ou nome ocupado."
  exit 1
fi
if ! printf '%s\n' "p:$event msm_drm:dsi_panel_get_mode_count" >> "$trace/kprobe_events"; then
  echo "Não foi possível registrar o evento."
  exit 1
fi
created=1
echo "Evento registrado, sem ativação."
if [ -r "$trace/events/kprobes/$event/enable" ]; then
  echo "Estado do evento: $(cat "$trace/events/kprobes/$event/enable")"
fi
cleanup || exit 1
