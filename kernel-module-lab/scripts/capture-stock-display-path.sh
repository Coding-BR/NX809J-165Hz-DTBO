#!/system/bin/sh
# Run over adb shell as root. No module loading or register writes.
set -eu
mode=${1:-preflight}
case "$mode" in preflight|capture|capture-settings|capture-activity|capture-oem) ;; *) echo "Modo inválido"; exit 2;; esac
[ "$(id -u)" = 0 ] || { echo "Root necessário"; exit 1; }
[ "$(getprop ro.product.device)" = NX809J ] || { echo "Aparelho diferente do NX809J"; exit 1; }
if [ "$mode" = capture-oem ]; then
    expected_services_sha=de2ea85944937470bfed7a31fb3215392d0b99983976b250b27219dee7b8d364
    actual_services_sha="$(sha256sum /system/framework/services.jar)"
    actual_services_sha=${actual_services_sha%% *}
    [ "$actual_services_sha" = "$expected_services_sha" ] ||
        { echo "Firmware diferente do mapeamento OEM. Captura cancelada"; exit 1; }
fi
trace=/sys/kernel/tracing
group="nx809j_$$"
inst="$trace/instances/$group"
registered=""
created=0
changed=0
settings_changed=0
activity_started=0
oem_changed=0
original_mode=

cleanup() {
    set +e
    if [ "$oem_changed" = 1 ]; then
        settings put system refresh_rate_mode "$original_mode"
        if [ "$(settings get system refresh_rate_mode)" = "$original_mode" ]; then
            echo "Modo OEM restaurado"
        else
            echo "AVISO: modo OEM não restaurado"
        fi
    fi
    if [ "$activity_started" = 1 ]; then
        am force-stop org.nx809j.displaylab.probe
        echo "Atividade encerrada"
    fi
    if [ "$settings_changed" = 1 ]; then
        settings delete system min_refresh_rate
        settings delete system peak_refresh_rate
        if [ "$(settings get system min_refresh_rate)" = null ] &&
           [ "$(settings get system peak_refresh_rate)" = null ]; then
            echo "Configurações restauradas"
        else
            echo "AVISO: configurações não restauradas"
        fi
    fi
    if [ "$changed" = 1 ]; then
        cmd display clear-user-preferred-display-mode 0
        if [ "$(cmd display get-user-preferred-display-mode 0)" = "User preferred display mode: null" ]; then
            echo "Preferência restaurada"
        else
            echo "AVISO: preferência não restaurada"
        fi
    fi
    if [ "$created" = 1 ]; then
        echo 0 > "$inst/tracing_on"
        [ ! -e "$inst/events/$group/enable" ] || echo 0 > "$inst/events/$group/enable"
    fi
    for event in $registered; do
        printf '%s\n' "-:$group/$event" >> "$trace/kprobe_events" ||
            echo "AVISO: não foi possível remover $group/$event"
    done
    if [ "$created" = 1 ]; then
        rmdir "$inst" || echo "AVISO: não foi possível remover $inst"
    fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir "$inst" || { echo "Não foi possível criar instância privada de tracing"; exit 1; }
created=1
echo 0 > "$inst/tracing_on"
echo 64 > "$inst/buffer_size_kb"
for pair in \
    connector:dsi_connector_get_modes \
    valid:dsi_conn_mode_valid \
    find:dsi_display_find_mode \
    validate:dsi_display_validate_mode \
    set:dsi_display_set_mode \
    switch:dsi_panel_switch \
    post:dsi_panel_post_switch
do
    event=${pair%%:*}
    symbol=${pair#*:}
    case "$event" in
        find|validate|set)
            printf 'p:%s/%s msm_drm:%s hz=+44($arg2):u32\n' "$group" "$event" "$symbol" >> "$trace/kprobe_events"
            ;;
        *)
            printf 'p:%s/%s msm_drm:%s\n' "$group" "$event" "$symbol" >> "$trace/kprobe_events"
            ;;
    esac ||
        { echo "Falha ao registrar $symbol"; exit 1; }
    registered="$event $registered"
done
for pair in find_ret:dsi_display_find_mode validate_ret:dsi_display_validate_mode set_ret:dsi_display_set_mode; do
    event=${pair%%:*}
    symbol=${pair#*:}
    printf 'r:%s/%s msm_drm:%s ret=$retval:s32\n' "$group" "$event" "$symbol" >> "$trace/kprobe_events" ||
        { echo "Falha ao registrar retorno de $symbol"; exit 1; }
    registered="$event $registered"
done
echo "Sondas temporárias registradas em $group"
if [ "$mode" = preflight ]; then
    echo "Preflight concluído sem ativar sondas ou alterar o display"
    exit 0
fi

preferred="$(cmd display get-user-preferred-display-mode 0)"
[ "$preferred" = "User preferred display mode: null" ] ||
    { echo "Preferência existente preservada. Captura cancelada"; exit 1; }
modes="$(cat /sys/class/drm/card0-DSI-1/modes)"
for hz in 144 120 90 60; do
    printf '%s\n' "$modes" | grep -Eq "^1216x2688x${hz}(cmd)?$" ||
        { echo "Modo original $hz ausente. Captura cancelada"; exit 1; }
done
if [ "$mode" = capture-settings ]; then
    [ "$(settings get system min_refresh_rate)" = null ] &&
    [ "$(settings get system peak_refresh_rate)" = null ] ||
        { echo "Configurações existentes preservadas. Captura cancelada"; exit 1; }
fi
if [ "$mode" = capture-oem ]; then
    original_mode="$(settings get system refresh_rate_mode)"
    case "$original_mode" in 0|1|2|3|4|5|6) ;; *)
        echo "Modo OEM desconhecido. Captura cancelada"; exit 1;;
    esac
fi
echo 1 > "$inst/events/$group/enable"
for hz in 144 120 90 60; do
    echo 0 > "$inst/tracing_on"
    : > "$inst/trace"
    echo 1 > "$inst/tracing_on"
    if [ "$mode" = capture-oem ]; then
        case "$hz" in 144) index=4;; 120) index=3;; 90) index=2;; 60) index=1;; esac
        oem_changed=1
        settings put system refresh_rate_mode "$index"
    elif [ "$mode" = capture-activity ]; then
        activity_started=1
        result="$(am start -W --activity-single-top -n org.nx809j.displaylab.probe/.ModeActivity --ei hz "$hz")"
        case "$result" in *"Status: ok"*) ;; *) echo "Falha ao abrir atividade de teste"; exit 1;; esac
    elif [ "$mode" = capture-settings ]; then
        settings_changed=1
        settings put system peak_refresh_rate "$hz.0"
        settings put system min_refresh_rate "$hz.0"
    else
        changed=1
        cmd display set-user-preferred-display-mode 1216 2688 "$hz" 0
    fi
    sleep 7
    echo 0 > "$inst/tracing_on"
    echo "ETAPA $hz Hz"
    if [ "$mode" = capture-oem ]; then
        echo "oem_result_hz=$(settings get global ScreenRefreshRateController_resultFps)"
    fi
    for sample in 1 2; do
        dumpsys SurfaceFlinger --displays | awk '
          !seen && /activeMode=/ && /resolution=1216x2688/ && match($0, /vsyncRate=[0-9.]+/) {
              value=substr($0, RSTART, RLENGTH); sub("vsyncRate=", "", value);
              print "active_sf_hz=" value; seen=1
          }
          END { if (!seen) print "active_sf_hz=unknown" }
        '
        [ "$sample" = 2 ] || sleep 2
    done
    awk '
      BEGIN { split("connector valid find validate set switch post find_ret validate_ret set_ret", n, " ") }
      { for (i=1;i<=10;i++) if (index($0, n[i] ":")) {
          count[i]++; if ($0 ~ /ret=-[0-9]+/) negative[i]++;
          if ($0 ~ /ret=/) reported[i]++;
          if ((n[i]=="find" || n[i]=="validate" || n[i]=="set") && match($0,/hz=[0-9]+/)) {
              hz=0+substr($0,RSTART+3,RLENGTH-3);
              if (hz>=1 && hz<=1000) modes[n[i] " " hz]++;
          }
      } }
      END {
          for (i=1;i<=10;i++) printf "%s calls=%d negative=%d reported=%d\n",n[i],count[i],negative[i],reported[i];
          for (key in modes) { split(key,parts," "); printf "mode %s hz=%s calls=%d\n",parts[1],parts[2],modes[key] }
      }
    ' "$inst/trace"
    sed -n '1,5p' "$inst/trace" | grep 'entries-in-buffer' || true
done
echo "Captura concluída"
