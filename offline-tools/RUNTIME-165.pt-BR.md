# Verificação de 165 Hz em tempo real

No NX809J analisado, com kernel 6.12.38, o conector DSI anunciou 60, 90, 120 e 144 Hz. O SurfaceFlinger também informou modos stock. A preferência Android de 165 Hz testada anteriormente foi removida após o ensaio, pois não acrescentou um modo ao DRM.

## Controles encontrados

- A árvore de dispositivos em `/sys/firmware/devicetree/base` é apresentada como somente leitura. O kernel analisado tem `CONFIG_OF_OVERLAY` desabilitado.
- A interface `/proc/driver/lcd_fps` existe. Na fonte de referência do fabricante, a função correspondente é marcada como não gravável pelo driver. O valor não comprova a frequência física do painel.
- `/sys/reg_debug/dwrite` e `dwritelp` permitem comandos DSI diretos. Eles não configuram por si só a temporização do controlador e a PHY. A escrita de registradores sem uma sequência validada pode danificar o painel.
- O código de referência do driver procura o modo nos modos do painel antes de aceitá-lo. A correspondência com o binário do firmware atual precisa ser validada antes de adaptar o driver. O módulo extraído do aparelho declara `vermagic=6.12.23-maybe-dirty-4k`, embora o kernel em execução informe 6.12.38.

## Caminhos possíveis

Para obter 165 Hz reais, os parâmetros do controlador, PHY e comandos de troca do painel precisam permanecer sincronizados. O candidato offline deste repositório representa essa alteração em um DTBO e ainda requer validação física.

Uma alternativa sem gravar DTBO exigiria adaptar o driver do painel em execução ou desenvolver um mecanismo específico para o módulo do firmware. Não foi encontrado um controle suportado que faça toda a alteração via shell no aparelho analisado. Root e Termux não habilitam automaticamente overlays ou novos modos. Um módulo de kernel experimental exigiria ABI e código compatíveis, recuperação e testes próprios.

## Diagnóstico sem alterações

No Termux, execute o script deste repositório com `sh offline-tools/probe_runtime_display.sh`. Algumas leituras, especialmente `dumpsys` e a configuração do kernel, podem exigir uma sessão root. O script não envia comandos ao painel e não grava partições.

Fontes técnicas

- [Linux Device Tree overlays](https://docs.kernel.org/devicetree/overlay-notes.html)
- [Código de referência do driver](https://github.com/Coding-BR/android_kernel_nubia_sm8850_qwjujube)
- [Referência do modo 165 Hz](https://github.com/KahramanEdit/NX809J-165Hz-DTBO/releases/tag/v1.2)
