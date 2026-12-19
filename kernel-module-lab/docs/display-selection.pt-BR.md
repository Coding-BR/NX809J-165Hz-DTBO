# Seleção de modos do painel NX809J

## Resultado

O módulo stock msm_drm contém as 21 funções analisadas. Nenhuma delas aparece na tabela de exportação do módulo. O observador externo pode tentar sondá-las por nome, conforme a política de Kprobes do aparelho. Ele não consegue chamá-las por ligação normal a símbolos exportados.

A análise não habilitou 165 Hz. Nenhuma partição foi gravada e nenhum módulo foi carregado nesta etapa.

## Evidência e limites

O binário local de referência tem SHA-256 registrado em `evidence/display-module-summary.json`. O relatório inclui chamadas diretas resolvidas e contagens de chamadas indiretas. Otimização, chamadas indiretas e comportamento em execução limitam as conclusões.

A [fonte de referência fixada](https://github.com/Coding-BR/android_kernel_nubia_sm8850_qwjujube/tree/efee6f411184886b0fbdaf63fc9db36b3ed96036/vendor/qcom/opensource/display-drivers/msm) foi compilada para comparação. A fonte não foi comprovada como origem exata do binário stock. Apenas `dsi_display_mode_match` teve palavras de instrução idênticas, em 272 bytes, sem relocações em ambos os objetos. A semelhança das demais funções não comprova equivalência de estruturas ou ABI.

## Caminho observado

1. A enumeração DRM obtém a quantidade e a lista de modos do display e os converte para modos DRM. Veja [dsi_drm.c](https://github.com/Coding-BR/android_kernel_nubia_sm8850_qwjujube/blob/efee6f411184886b0fbdaf63fc9db36b3ed96036/vendor/qcom/opensource/display-drivers/msm/dsi/dsi_drm.c#L1189-L1251).
2. A validação procura o modo e verifica sua compatibilidade. Na referência, a busca compara parâmetros de modos em cache e pode retornar `-ENOENT`. Veja [a busca](https://github.com/Coding-BR/android_kernel_nubia_sm8850_qwjujube/blob/efee6f411184886b0fbdaf63fc9db36b3ed96036/vendor/qcom/opensource/display-drivers/msm/dsi/dsi_display.c#L8256-L8345) e [a validação](https://github.com/Coding-BR/android_kernel_nubia_sm8850_qwjujube/blob/efee6f411184886b0fbdaf63fc9db36b3ed96036/vendor/qcom/opensource/display-drivers/msm/dsi/dsi_display.c#L8480-L8536).
3. Na referência, os modos são construídos a partir dos dados do painel e mantidos em memória. Veja [a criação dos modos](https://github.com/Coding-BR/android_kernel_nubia_sm8850_qwjujube/blob/efee6f411184886b0fbdaf63fc9db36b3ed96036/vendor/qcom/opensource/display-drivers/msm/dsi/dsi_display.c#L7917-L7983) e [a leitura dos dados do painel](https://github.com/Coding-BR/android_kernel_nubia_sm8850_qwjujube/blob/efee6f411184886b0fbdaf63fc9db36b3ed96036/vendor/qcom/opensource/display-drivers/msm/dsi/dsi_panel.c#L5047-L5078).
4. A troca envolve controlador, PHY e comandos do painel. O binário stock contém chamadas para partes desse caminho. Veja [a aplicação do modo](https://github.com/Coding-BR/android_kernel_nubia_sm8850_qwjujube/blob/efee6f411184886b0fbdaf63fc9db36b3ed96036/vendor/qcom/opensource/display-drivers/msm/dsi/dsi_display.c#L8538-L8593) e [os comandos de troca](https://github.com/Coding-BR/android_kernel_nubia_sm8850_qwjujube/blob/efee6f411184886b0fbdaf63fc9db36b3ed96036/vendor/qcom/opensource/display-drivers/msm/dsi/dsi_panel.c#L5860-L5901).

O perfil local contém 65 propriedades para 165 Hz e sequências de retorno a 60, 90, 120 e 144 Hz. A soma aritmética dos campos resulta em 1244 × 2760 × 165, equivalente a 566.517.600 pixels/s. Isso não valida clocks, DSC, PHY, comandos ou a frequência física. Os detalhes estão em `evidence/profile-summary.json`.

## Compilação

Seis objetos DSI/SDE foram compilados em Docker contra a base experimental OP15r 6.12.38, com cabeçalhos adicionais fixados da fonte de referência. A compilação completa falhou em `sde_hdcp_version`, sem declaração real disponível nessa configuração. Uma tentativa anterior também encontrou tipos conflitantes para `spec_sync_wait_bind_array`. O script substitui cabeçalhos vazios apenas na cópia isolada e remove a inclusão de declarações sintéticas do Kbuild. Não foi produzido um driver completo pronto para uso.

O observador 0.2.0 foi compilado separadamente. Sem `observe=1`, não registra sondas. Com essa opção, tenta registrar cinco sondas de retorno e expõe contadores no parâmetro de leitura `stats`. Se uma falhar, desfaz as anteriores. As sondas podem acrescentar sobrecarga. A validação offline encontrou oito imports versionados sem divergências na tabela de símbolos disponível. Isso não garante aceitação da assinatura ou carregamento no aparelho. O ZIP KernelSU de diagnóstico continua sendo uma ação de consulta e não carrega o observador.

## Reproduzir

Na raiz do repositório, com a base Docker preparada conforme o README e nomes novos para cada execução,

```powershell
$lab = (Resolve-Path .\kernel-module-lab).Path
$out = Join-Path $lab 'build\display-analysis'
New-Item -ItemType Directory -Force -Path $out | Out-Null
$source = Join-Path $lab 'build\redmagic-source-new'
$tar = Join-Path $out 'redmagic-display-new.tar'
python "$lab\scripts\fetch-display-checkout.py" --output $source
python "$lab\scripts\export-display-source.py" --repo $source --output $tar
docker run --rm --network none --mount type=volume,source=nx809j-op15r-61238-source,target=/work --mount type=volume,source=nx809j-61238-work,target=/reference,readonly --mount "type=bind,source=$lab,target=/lab,readonly" --mount "type=bind,source=$tar,target=/reference-source.tar,readonly" --mount "type=bind,source=$out,target=/out" --entrypoint /bin/bash nx809j-61238-builder:local /lab/scripts/check-redmagic-display-build.sh new objects
```

O checkout parcial usa a rede. A exportação verifica os blobs Git e o SHA-256 do arquivo. A compilação fica sem rede e usa uma cópia isolada. O modo `modules` tenta a compilação completa e pode falhar conforme registrado. Os destinos devem ser novos.

## Próximos passos

A seleção e a troca dos modos originais foram observadas no aparelho por sondas temporárias. Veja [a validação em execução](stock-display-runtime.pt-BR.md). Qualquer alteração de temporização ainda exige revisão de assinatura, políticas do aparelho e recuperação.

Para implementar um modo adicional, ainda é preciso identificar a fonte exata ou comprovar compatibilidade suficiente, integrar os dados do painel ao ciclo de vida do driver e testar a enumeração DRM, validação, troca e retorno. Um módulo externo não dispõe de uma API exportada para inserir modos nesse driver. Alterar apenas um valor de Hz não resolve a sincronização do painel. A medição física permanece pendente.
