# Validação dos modos originais no NX809J

## Resultado no aparelho

O teste usou os modos oferecidos pelo próprio sistema REDMAGIC. Foram observados os argumentos da busca, validação e aplicação no `msm_drm`. Os retornos monitorados não tiveram valores negativos durante a captura.

| Pedido OEM | SurfaceFlinger nas amostras | Argumento observado em `dsi_display_set_mode` |
| --- | --- | --- |
| 144 Hz | 144 e 144 Hz | 144 Hz |
| 120 Hz | 120 e 60 Hz | 120 Hz |
| 90 Hz | 90 e 90 Hz | 90 Hz |
| 60 Hz | 60 e 60 Hz | 60 Hz |

O driver também executou as funções de troca e pós-troca em cada etapa. A enumeração de conectores e a função `dsi_conn_mode_valid` não foram chamadas na janela observada, possivelmente porque os modos já estavam em cache. Não foi forçada uma nova enumeração.

As taxas do SurfaceFlinger são relatórios do sistema. A cadência física do painel não foi medida com equipamento externo. A segunda amostra de 120 Hz retornou a 60 Hz, mostrando que a política do sistema pode mudar a taxa durante o ensaio.

Os dados estão em `evidence/stock-display-oem-runtime.json`. A leitura do campo de frequência no segundo argumento usa o deslocamento 44, inferido da fonte de referência e da correspondência das instruções de `dsi_display_mode_match` com o stock. A inferência não certifica todo o layout de estruturas. As contagens podem incluir atividade concorrente. O relatório registra os eventos presentes no buffer e as escritas informadas pelo tracing.

## Como o REDMAGIC seleciona os modos

A análise local de `GlobalSettingFpsController.convertModeToValue` encontrou os índices em `evidence/oem-mode-map.json`. O sistema usa `refresh_rate_mode` para a seleção. Os índices 1 a 4 correspondem a 60, 90, 120 e 144 Hz. O índice 0 é automático.

O código também contém conversões para 165 e 185 Hz. O painel stock deste aparelho anunciou somente 60, 90, 120 e 144 Hz. A presença das conversões não comprova suporte do painel. O teste não selecionou os índices 5 ou 6.

Pedidos por preferência de janela e pelas taxas genéricas do Android permaneceram em 60 Hz em parte dos ensaios. A seleção nativa OEM permitiu observar a aplicação dos quatro modos. O controle de janela está registrado em `evidence/stock-display-mode-arguments-v2.json`.

## Segurança e estado final

As definições de sondas foram temporárias e ativadas somente em uma instância própria de tracing. Após o teste, elas foram removidas. A configuração OEM original, índice 4, foi restaurada. As taxas genéricas permaneceram sem valores definidos. O aplicativo temporário de teste foi removido após o ensaio correspondente. Nenhum módulo foi carregado e nenhuma partição foi gravada.

O ensaio OEM só aceita o SHA-256 do `services.jar` analisado. Uma versão diferente do firmware exige nova análise do mapeamento. O script não tenta habilitar 165 Hz.

## Reprodução

O pré-teste registra e remove as sondas sem ativá-las. Ele requer ADB root e acesso ao tracing do NX809J.

```powershell
python kernel-module-lab/scripts/run-stock-display-capture.py
```

A captura abaixo altera temporariamente a seleção nativa e restaura o índice anterior. Use um aparelho disponível para o ensaio.

```powershell
python kernel-module-lab/scripts/run-stock-display-capture.py --capture --oem --output kernel-module-lab/build/stock-oem-new.json
```

Para repetir a análise do mapeamento, obtenha `services.jar` por ADB e use o `apkanalyzer` do Android SDK para gerar a saída local. Mantenha o JAR e o texto decompilado em `build/`, que é ignorado pelo Git.

```powershell
$dir = 'kernel-module-lab/build/display-policy-analysis'
New-Item -ItemType Directory -Force $dir | Out-Null
adb pull /system/framework/services.jar "$dir/services.jar"
$analyzer = Join-Path $env:LOCALAPPDATA 'Android\Sdk\cmdline-tools\latest\bin\apkanalyzer.bat'
& $analyzer dex code --class com.android.server.am.GlobalSettingFpsController "$dir/services.jar" | Set-Content -Encoding utf8 "$dir/GlobalSettingFpsController.smali"
python kernel-module-lab/scripts/analyze-oem-mode-map.py --smali "$dir/GlobalSettingFpsController.smali" --services-jar "$dir/services.jar"
```

Os métodos alternativos `--settings` e `--activity-apk` servem como controles. A atividade requer o APK gerado por `scripts/build-display-test-app.ps1`. O programa verifica a identidade do pacote, instala-o temporariamente e tenta removê-lo ao terminar.

## Próxima etapa

A seleção nativa dos modos originais foi observada. Para 165 Hz ainda é necessário fornecer ao driver um modo válido e suas sequências de painel, preservar os modos originais e validar a troca e o retorno. A análise estática anterior explica por que uma opção do serviço Android, sozinha, não cria um modo no driver. Consulte [a análise de seleção](display-selection.pt-BR.md).
