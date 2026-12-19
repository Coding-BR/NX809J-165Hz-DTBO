# NX809J Display Lab

Laboratório para desenvolver um módulo KernelSU que permita investigar 165 Hz no REDMAGIC 11 Pro NX809J sem gravar um novo DTBO. O projeto preserva os arquivos do aparelho e produz os experimentos em Docker.

## Estado

| Etapa | Resultado |
| --- | --- |
| DTBO 165 Hz adaptado ao stock | Auditado offline |
| Identificação da base GKI em uso | Imagem WildKernels OP15r coincide com o boot ativo |
| Verificação dos arquivos REDMAGIC | DTBO ativo e msm_drm coincidem com as cópias stock locais |
| Fonte e compilador OP15r | Fixados em `source-lock.json` |
| ABI estável GKI | `module_layout` coincide com o módulo do aparelho usando `KBUILD_GENDWARFKSYMS_STABLE=1` |
| Caminho de seleção de modos | 21 funções analisadas no módulo stock |
| Fonte de display de referência | Seis objetos compilados, driver completo ainda falha |
| Observador do kernel 0.2.0 | Compilado offline, com 8 imports versionados validados |
| Habilitação dinâmica de 165 Hz | Ainda não implementada ou validada |
| Modos originais no aparelho | Seleção e troca observadas em 60, 90, 120 e 144 Hz |

A imagem de referência identifica o GKI utilizado no boot. O DTBO ativo e o msm_drm.ko coincidem com as cópias locais do REDMAGIC. Os demais módulos de fabricante não foram substituídos nesta etapa. Nenhuma partição foi gravada e nenhum módulo foi carregado.

## Arquivos

- `source-lock.json` fixa versões, hashes e procedência.
- `kmod/` contém o observador. A opção `observe=1` tenta registrar cinco sondas de retorno com contadores em `stats`. Sem essa opção, nenhuma sonda é registrada.
- `kernelsu/` contém os arquivos do ZIP de diagnóstico manual. Ele não habilita 165 Hz nem carrega um módulo no kernel.
- `scripts/` contém a extração de perfil, a comparação de ABI, a verificação da imagem e a preparação de fontes.
- `evidence/target-components.json` registra hashes publicáveis do aparelho.
- `evidence/validation-summary.json` e `evidence/runtime-symbol-summary.json` registram os resultados das comparações.
- `evidence/private/` e `build/` são locais e ignorados pelo Git. Guardam configuração, binários e logs.

Leia [a validação técnica](docs/validation.pt-BR.md) a [análise de seleção de modos](docs/display-selection.pt-BR.md) e [o ensaio no aparelho](docs/stock-display-runtime.pt-BR.md) antes de usar qualquer artefato.

Consulte também a [comparação REDMAGIC e OnePlus](docs/compare-display-sources.pt-BR.md).

## Testes locais

Na raiz do repositório:

```powershell
python -m unittest discover -s kernel-module-lab/tests -p 'test_*.py' -v
python kernel-module-lab/scripts/build-ksu-zip.py --output kernel-module-lab/build/nx809j-display-lab-diagnostic.zip
```

O ZIP de diagnóstico recusa sobrescrever uma saída existente. Use `--force` apenas para substituir uma saída gerada. A ação manual consulta informações por padrão.

## Verificar a imagem de referência

Baixe o ZIP do [release v2.4.0-r1](https://github.com/WildKernels/OnePlus_KernelSU_SUSFS/releases/tag/v2.4.0-r1) e use o arquivo OP15r indicado em `source-lock.json`. Com ADB autorizado e root disponível:

```powershell
python kernel-module-lab/scripts/verify-op15r-image.py --release-zip CAMINHO_DO_ZIP --adb
```

A opção `--adb` lê a partição de boot ativa em memória. Também é possível usar `--boot-image CAMINHO_DO_BOOT` para verificar uma cópia local.

## Preparar e compilar no Docker

O laboratório usa Docker Desktop, a imagem local `nx809j-61238-builder:local` e o volume de ferramentas Rust e bindgen `nx809j-61238-work`. O download da árvore e do Clang ocupa vários GB. As fontes ficam no volume `nx809j-op15r-61238-source`.

No PowerShell, na raiz do repositório:

```powershell
$lab = (Resolve-Path .\kernel-module-lab).Path
$out = Join-Path $lab 'build\op15r'
New-Item -ItemType Directory -Force -Path $out | Out-Null
docker volume create nx809j-op15r-61238-source
docker run --rm --mount type=volume,source=nx809j-op15r-61238-source,target=/work --mount "type=bind,source=$lab,target=/lab,readonly" --entrypoint python3 nx809j-61238-builder:local /lab/scripts/fetch-op15r-source.py --root /work
docker run --rm --network none --mount type=volume,source=nx809j-op15r-61238-source,target=/work --mount "type=bind,source=$lab,target=/lab,readonly" --entrypoint python3 nx809j-61238-builder:local /lab/scripts/prepare-op15r.py --name op15r-new
docker run --rm --network none --mount type=volume,source=nx809j-op15r-61238-source,target=/work --mount type=volume,source=nx809j-61238-work,target=/reference,readonly --mount "type=bind,source=$lab,target=/lab,readonly" --mount "type=bind,source=$out,target=/out" --entrypoint /bin/bash nx809j-61238-builder:local /lab/scripts/build-op15r-observer.sh op15r-new
```

A pasta local do laboratório deve conter o arquivo `evidence/private/running-kernel.config`, obtido de forma autorizada de `/proc/config.gz`. A preparação recusa um nome existente. Escolha outro nome para repetir. A compilação gera os símbolos internos do kernel e compila o observador. Ela não grava o kernel nem acessa o telefone.

O script aplica passos selecionados do workflow WildKernels fixado em `source-lock.json`. Os passos de empacotamento de módulos de fabricante são omitidos. O experimento reproduz apenas uma base de compilação e exige comparação da ABI antes de qualquer carga.

```powershell
python kernel-module-lab/scripts/validate-observer.py --observer kernel-module-lab/build/op15r/op15r-new-stable/nx809j_display_observer.op15r.ko --target-module kernel-module-lab/evidence/private/msm_drm.stock.ko --symvers kernel-module-lab/build/op15r/op15r-new-stable/vmlinux.symvers
```

Para localizar imports ausentes da tabela compilada, com o telefone conectado e root autorizado, execute opcionalmente

```powershell
python kernel-module-lab/scripts/audit-runtime-symbols.py --target-module kernel-module-lab/evidence/private/msm_drm.stock.ko --symvers kernel-module-lab/build/op15r/op15r-new-stable/vmlinux.symvers --adb
```

Essa leitura não retém endereços de kernel. A presença de um nome em kallsyms não comprova exportação ou CRC.

Uma saída com CRCs diferentes impede tratar o resultado como compatível. A tabela `vmlinux.symvers` contém exportações internas do kernel. Ela não representa os módulos de fabricante.

## Perfil de 165 Hz

```powershell
python kernel-module-lab/scripts/extract-panel-profile.py --stock device-backup-20261021/dtbo_a_before.img --candidate offline-candidate/nx809j_165_unsigned.dtbo --reference release-v1.2/dtbo_v2_165.img --output kernel-module-lab/build/nx809j-165-profile.json
python kernel-module-lab/scripts/verify-panel-profile.py kernel-module-lab/build/nx809j-165-profile.json
```

Os arquivos de entrada devem ser as cópias locais correspondentes. O perfil contém temporizações e sequências de retorno. Ele permanece offline e ainda não é aplicado pelo observador.

## Próximas etapas

1. Revisar as dependências de fabricante e a política de assinatura antes de qualquer teste de carga.
2. Usar a [validação dos modos originais](docs/stock-display-runtime.pt-BR.md) para projetar a publicação de um modo adicional.
3. Projetar a sincronização entre DSI, PHY e sequências do oscilador, incluindo retorno aos modos originais.
4. Planejar testes controlados e recuperação antes de carregar código no kernel.
5. Medir a cadência física do painel. Uma indicação de 165 Hz no Android, sozinha, não comprova a frequência física.

A procedência da fonte de display e os resultados da compilação isolada estão em `display-reference-lock.json` e `evidence/display-build-summary.json`. O observador permanece sem teste em execução.
