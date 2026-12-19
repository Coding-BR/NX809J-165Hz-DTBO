# Escolha da fonte do driver de display

## Recomendação

Use a árvore REDMAGIC fixada em `display-reference-lock.json` como referência inicial. A fonte OnePlus SM8850 serve para consultar diferenças e dependências. Nenhuma das duas foi comprovada como a origem exata do `msm_drm` stock do aparelho.

A prioridade é obter a fonte e a configuração correspondentes ao firmware atual. A base GKI OP15r usada no Docker é experimental. O mesmo chipset e a versão 6.12.38 não garantem compatibilidade de módulos ou do painel.

## Resultado do ensaio offline

- A [referência REDMAGIC](https://github.com/Coding-BR/android_kernel_nubia_sm8850_qwjujube/tree/efee6f411184886b0fbdaf63fc9db36b3ed96036/vendor/qcom/opensource/display-drivers) foi comparada à [fonte oficial OnePlus SM8850](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8850/tree/4c03af1d6d462b9573a7a9f85b983c6bae49497a/vendor/qcom/opensource/display-drivers).
- Seis objetos DSI/SDE compilaram em cada árvore, usando a mesma base experimental e cabeçalhos REDMAGIC fixados.
- Na comparação de palavras de instrução das 21 funções com o stock, REDMAGIC ficou mais próxima em 17 e houve empate em 4. OnePlus ficou à frente em nenhuma. Só `dsi_display_mode_match` da referência REDMAGIC teve palavras idênticas, em 272 bytes, sem relocações.
- A compilação completa REDMAGIC parou em `sde_hdcp_version`. A tentativa OnePlus parou por falta dos cabeçalhos Gunyah `gh_rm_drv.h` e `gh_msgq.h` nessa base. Isso não avalia a compilação oficial da OnePlus.
- Os modos originais 60, 90, 120 e 144 Hz foram observados anteriormente no aparelho. Os ensaios desta comparação foram offline. Nenhum módulo foi carregado, nenhuma partição foi gravada e 165 Hz não foi ativado.

A métrica compara palavras de instrução e é sensível ao compilador e às opções de compilação. A comparação de opcodes ignora operandos. Igualdade ou semelhança não comprova equivalência semântica, ABI, suporte físico do painel ou segurança de uma troca de modo.

## Próximos passos

1. Identificar a árvore e os cabeçalhos da versão exata do firmware, incluindo a configuração e as versões de símbolos dos módulos do fabricante.
2. Resolver as dependências reais do build completo e comparar importações e CRCs com o stock. Investigar diferenças de estrutura antes de considerar um módulo utilizável.
3. Verificar no caminho de enumeração e validação como os dados do painel chegam ao driver. Confirmar as temporizações, DSC, clocks, PHY e os comandos de retorno.
4. Planejar um ensaio reversível apenas depois de validar a compatibilidade. Medir a frequência física para confirmar 165 Hz.

## Reproduzir a comparação

Os resultados publicáveis estão em `evidence/reference-vs-stock.json`, `evidence/oneplus-reference-vs-stock.json` e `evidence/display-source-comparison.json`. Os arquivos de origem e o módulo stock permanecem locais. As versões estão fixadas nos dois arquivos de lock.

Na raiz do repositório, o resumo pode ser reproduzido com

~~~powershell
python kernel-module-lab/scripts/summarize-display-comparison.py --redmagic kernel-module-lab/evidence/reference-vs-stock.json --oneplus kernel-module-lab/evidence/oneplus-reference-vs-stock.json
~~~

Para reconstruir o arquivo OnePlus, prepare a base Docker e exporte a referência REDMAGIC conforme `display-selection.pt-BR.md`. Em seguida, use caminhos novos

~~~powershell
$lab = (Resolve-Path .\kernel-module-lab).Path
$out = Join-Path $lab 'build\display-analysis'
$source = Join-Path $lab 'build\oneplus-source-new'
$redTar = Join-Path $out 'redmagic-display-new.tar'
$tar = Join-Path $out 'oneplus-display-new.tar'
python "$lab\scriptsetch-display-checkout.py" --reference oneplus --output $source
python "$lab\scripts\export-oneplus-display-source.py" --repo $source --red-headers-tar $redTar --output $tar
docker run --rm --network none -e DISPLAY_REFERENCE_LOCK=oneplus-display-reference-lock.json --mount type=volume,source=nx809j-op15r-61238-source,target=/work --mount type=volume,source=nx809j-61238-work,target=/reference,readonly --mount "type=bind,source=$lab,target=/lab,readonly" --mount "type=bind,source=$tar,target=/reference-source.tar,readonly" --mount "type=bind,source=$out,target=/out" --entrypoint /bin/bash nx809j-61238-builder:local /lab/scripts/check-redmagic-display-build.sh oneplus-new objects
~~~

A exportação verifica os blobs Git e o SHA-256. O ensaio não carrega o driver.
