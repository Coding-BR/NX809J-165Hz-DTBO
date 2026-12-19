# Adaptação offline do DTBO do NX809J

Os scripts geram um candidato experimental para o painel BF375/RM692H5 `magic`. Eles não se conectam ao telefone e não gravam partições. O candidato é unsigned e não está pronto para instalação.

## O que é verificado

- O DTBO original é a base da adaptação.
- Os modos de 60, 90, 120 e 144 Hz devem corresponder às propriedades de referência. Os comandos de transição são verificados separadamente.
- Somente a entrada selecionada é alterada. As demais entradas são preservadas byte a byte.
- O modo de 165 Hz é derivado do modo de 144 Hz da base. A sequência DSI e os valores são comparados com a referência v1.2.
- O script interrompe a geração se a estrutura ou os valores esperados divergirem.

O aparelho analisado informou bootloader bloqueado e Verified Boot verde. A existência de root não garante que um DTBO alterado seja aceito no boot. A validação estrutural não comprova funcionamento do painel nem segurança elétrica. Overclock pode danificar a tela. Não grave o candidato sem um caminho de recuperação e uma solução legítima de assinatura/verificação compatível com o aparelho.

## Gerar localmente

Obtenha o DTBO stock do seu próprio aparelho por um método somente leitura. Mantenha o backup original fora do Git. A referência utilizada é o asset `dtbo_v2_165.img` da [versão v1.2](https://github.com/KahramanEdit/NX809J-165Hz-DTBO/releases/tag/v1.2). O script confere o SHA-256 desse arquivo.

```powershell
python offline-tools/build_candidate.py --stock caminho/stock.img --reference caminho/dtbo_v2_165.img --output offline-candidate/nx809j_165_unsigned.dtbo --report offline-candidate/build-report.json
```

Os caminhos de saída precisam ser novos. O resultado contém o payload DTBO sem assinatura ou rodapé AVB. O relatório registra os hashes e as limitações.

Para auditar as alterações de propriedades contra a base e a referência, execute

```sh
python3 offline-tools/audit_candidate.py --stock caminho/stock.img --candidate offline-candidate/nx809j_165_unsigned.dtbo --reference caminho/dtbo_v2_165.img
```

A auditoria exige que apenas a entrada 26 mude, que os quatro modos existentes recebam apenas a alteração de comando de transição e que o novo modo corresponda à referência.

## Validação independente

Em Linux com `device-tree-compiler` e Python 3 instalados, execute

```sh
python3 offline-tools/validate_dtc.py caminho/stock.img offline-candidate/nx809j_165_unsigned.dtbo
```

O teste usa `dtc` e `fdtget` para decodificar as 41 entradas e confirmar os cinco modos. O teste foi executado em um contêiner Docker descartável com o DTBO stock do aparelho analisado. O caminho do nó `fragment@123` é específico dessa base.

## Conferir a referência do Verified Boot

Com uma cópia somente leitura do `vbmeta` correspondente ao slot, é possível comparar o descritor de hash com os dois arquivos. O comando retorna código 2 se algum deles não corresponder.

```sh
python3 offline-tools/check_avb_hash.py --vbmeta caminho/vbmeta.img --stock caminho/stock.img --candidate offline-candidate/nx809j_165_unsigned.dtbo
```

No aparelho analisado, o descritor de `vbmeta_a` correspondeu ao DTBO original e divergiu do candidato. O teste compara hashes e não verifica a assinatura do `vbmeta`. A validação criptográfica do dispositivo depende da cadeia de confiança do fabricante. Consulte a [documentação do Android Verified Boot](https://android.googlesource.com/platform/external/avb/+/refs/heads/main/README.md).

Os arquivos de firmware, backups e candidatos ficam fora do Git por padrão. O repositório contém somente ferramentas e documentação para reproduzir a análise.
