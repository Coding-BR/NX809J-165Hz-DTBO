# Viabilidade de 165 Hz via KernelSU

## Resultado

O KernelSU pode distribuir scripts e, em princípio, iniciar o carregamento de um módulo de kernel compatível. Ainda não há implementação validada que habilite 165 Hz em memória neste aparelho. O ZIP do KernelSU sozinho não acrescenta o modo ao driver.

## Evidências do NX809J analisado

- Kernel em execução: 6.12.38-android16-OP-WILD. KernelSU informou versão 3.4.2-405.
- CONFIG_MODULES, CONFIG_MODVERSIONS, CONFIG_KPROBES, CONFIG_KRETPROBES e CONFIG_CFI_CLANG estão habilitados. O carregamento de módulos não está globalmente desativado. Isso não comprova a aceitação de um novo .ko.
- CONFIG_OF_OVERLAY está desabilitado. Os modos DSI anunciados são 60, 90, 120 e 144 Hz.
- O msm_drm.ko extraído possui funções internas como dsi_panel_get_mode e dsi_display_find_mode. Elas não aparecem como símbolos exportados no binário examinado. O módulo não contém BTF de depuração disponível no aparelho.
- O kernel expõe register_kprobe e unregister_kprobe. Um evento temporário para dsi_panel_get_mode_count foi registrado pela interface de tracing, permaneceu desativado e foi removido. Nenhum comando foi enviado ao painel. O teste confirma somente a instrumentação oferecida por essa interface.
- A implementação de referência consulta os modos da árvore de dispositivos na inicialização e mantém uma lista de modos alocada no driver. Alterar apenas um número ou a preferência do Android não cria um modo válido.

## O que falta demonstrar

1. A configuração do kernel em execução foi extraída localmente de /proc/config.gz. Ainda são necessários cabeçalhos, ferramenta de compilação e símbolos de versão correspondentes. O kernel informa Clang 20. Os artefatos locais encontrados para outro kernel não servem como prova de compatibilidade.
2. Validar a ABI e as estruturas internas do msm_drm deste firmware. O código de referência consultado é de outra compilação e pode divergir.
3. Projetar uma integração que registre o modo e mantenha sincronizados os parâmetros DSI/PHY, os comandos do painel e a volta aos modos originais. Instrumentação de funções por si só não implementa isso.
4. Validar primeiro o carregamento e a remoção de um módulo sem alterações de hardware. Qualquer teste que mude o driver exige um plano de recuperação e pode travar o aparelho.
5. Somente depois considerar um pacote KernelSU, inicialmente com ativação manual e desativação documentada. Uma medição física de 165 Hz continua necessária.

## Diagnóstico

O script check_ksu_feasibility.sh é somente leitura por padrão. Execute com sh no Android. A opção --probe exige root e registra um evento temporário desativado, removendo-o em seguida. Ela não carrega módulos nem altera a tela.

Referências

- [Módulos KernelSU](https://github.com/tiann/KernelSU/blob/main/website/docs/guide/module.md)
- [Compatibilidade de módulos Android](https://source.android.com/docs/core/architecture/kernel/abi-monitor)
- [Eventos kprobe](https://docs.kernel.org/trace/kprobetrace.html)
- [Proveniência do laboratório RM11](https://github.com/Coding-BR/rm11pro-canoe-dock/blob/main/docs/project-notes/13-kernel-lab-provenance.md) descreve uma base de referência com lacunas de código.
