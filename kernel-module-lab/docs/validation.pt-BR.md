# Validação técnica

## Aparelho e componentes

O aparelho respondeu com `6.12.38-android16-OP-WILD` e slot ativo `_a`. A imagem do kernel extraída em memória da partição ativa coincidiu byte a byte com a imagem do release OP15r v2.4.0-r1. O SHA-256 é `a9c78c14e7f34f2500f6e0c7af57738b6349cee9b793ae647be36e288e4062ff`. A configuração incorporada também coincidiu com `/proc/config.gz`.

Os hashes do DTBO ativo e de `/vendor_dlkm/lib/modules/msm_drm.ko` coincidiram com as cópias locais do aparelho. As verificações usaram leitura por ADB. Nenhuma partição foi gravada e nenhum módulo foi carregado.

## Procedência da compilação

O [release WildKernels](https://github.com/WildKernels/OnePlus_KernelSU_SUSFS/releases/tag/v2.4.0-r1) e o [log OP15r](https://github.com/WildKernels/OnePlus_KernelSU_SUSFS/actions/runs/42640474750/job/129240032662) identificam a configuração e o compilador Clang r547379. A revisão LLVM do compilador local coincide com a indicada pelo kernel. O número de pacote do Clang local é diferente.

O [manifesto OP15r](https://github.com/WildKernels/OnePlus_KernelSU_SUSFS/blob/10f9741ee0bbff5adf69f3260019c7ec5ba63be1/manifests/a16/oneplus_15r_w.xml) aponta para a árvore comum OnePlus. Os commits da árvore e de alguns patches foram selecionados pelo histórico anterior à execução. O processo aplica passos selecionados do workflow fixado, preserva as fontes originais e ignora o empacotamento de módulos de fabricante. A reprodução completa do binário original ainda não foi demonstrada.

A configuração exposta pelo release contém opções mascaradas pelo patch `fake_config.patch`. O build experimental reativa `TCP_CONG_ADVANCED` e `IP6_NF_NAT` conforme o workflow antes de chamar `olddefconfig`. A diferença de texto da versão do compilador fica registrada no log.

## ABI

A compilação anterior 6.12.38-4k apresentava 425 CRCs diferentes entre 636 símbolos comuns com o módulo `msm_drm`. O número da versão do kernel isoladamente não estabelecia compatibilidade.

Na árvore OP15r preparada, a geração comum de CRC produziu `0x28f21d8a` para `module_layout`. A opção `--stable` do `gendwarfksyms` produziu `0xe976b219`, igual ao valor importado pelo módulo stock. A compilação usa `KBUILD_GENDWARFKSYMS_STABLE=1`.

O `modpost` gerou 18.197 exportações internas. Dos 766 imports versionados de `msm_drm.ko`, 635 estavam nessa tabela e todos os CRCs coincidiram. Os 131 restantes apareceram em `/proc/kallsyms` associados a módulos carregados. Essa presença não valida seus CRCs nem a política de assinatura. O símbolo `dsi_display_find_mode` apareceu em `msm_drm`.

O observador compilou com oito imports versionados presentes na tabela gerada e CRCs coincidentes. Os sinalizadores de `vermagic` coincidem com o módulo stock. A versão textual inicial difere e o código `same_magic` do kernel preparado ignora esse campo quando há CRCs.

A tentativa inicial de vincular `vmlinux` falhou na etapa de BTF com `load BTF from vmlinux: Invalid argument`. A geração de símbolos por `modpost` e a compilação do observador foram concluídas separadamente. O observador foi vinculado sem BTF porque `vmlinux` não estava disponível. A reprodução integral do kernel e a compatibilidade em execução continuam pendentes.

A preparação foi repetida do zero em outro diretório. A comparação das árvores comuns preparadas não encontrou diferenças, excluindo metadados Git. Os resultados publicáveis estão em `evidence/validation-summary.json` e `evidence/runtime-symbol-summary.json`.

O módulo stock declara `6.12.23-maybe-dirty-4k SMP preempt mod_unload modversions aarch64` em `vermagic`. Os demais campos de `vermagic`, os CRCs e as políticas do aparelho precisam ser verificados.

Uma correspondência de CRCs é evidência parcial de ABI. Ainda são necessárias verificações de dependências, assinatura, políticas do aparelho e comportamento em execução.

## Display

O DTBO candidato altera a entrada 26 e preserva as outras 40. O perfil contém 65 propriedades para 165 Hz e sequências de retorno aos modos de 60, 90, 120 e 144 Hz. O candidato não é assinado e permanece offline.

O observador conta chamadas de `msm_drm:dsi_display_find_mode` quando `observe=1`. Sua função padrão é passiva. O código não publica modos, não envia comandos DSI e não altera a tela. A interface de sobreposição de árvores estava desativada no kernel observado. As funções internas analisadas não estavam exportadas para ligação direta.

Alterações de temporização e oscilador podem causar falhas de tela, instabilidade ou danos ao painel. Um teste de módulo de kernel exige recuperação preparada e revisão específica.

A [validação em execução](stock-display-runtime.pt-BR.md) registra a seleção dos modos originais. A [análise de seleção de modos](display-selection.pt-BR.md) registra a comparação com a fonte de referência e os resultados da compilação offline. A compatibilidade integral e a execução continuam sem validação.

## Referências

- [KernelSU, módulos e ações](https://kernelsu.org/guide/module.html)
- [Android, módulos carregáveis](https://source.android.com/docs/core/architecture/kernel/loadable-kernel-modules)
- [Android, monitoramento da ABI](https://source.android.com/docs/core/architecture/kernel/abi-monitor)
- [Linux, Kprobes](https://docs.kernel.org/trace/kprobes.html)
