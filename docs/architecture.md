# Arquitetura

O código importável fica em `src/`. A instalação editável mantém os imports `rain` e `production` e os comandos podem ser executados de qualquer diretório. Os presets acompanham o pacote Python em `src/rain/presets/`.

## Motor

`rain.engine` resolve ambientes, valida controles e combina camadas. Chuva, contatos e trovões ficam em `rain.models.modern` e `rain.models.legacy`. As interfaces `rain.noise`, `rain.surfaces`, `rain.thunder` e `rain.wind` selecionam modelos. Agendamento, propagação, acústica e mixagem são compartilhados.

| Família | Comportamento |
|---|---|
| `modern` | Chuva field, contatos molhados amortecidos e trovão de fonte extensa aprovados |
| `legacy` | Síntese anterior mantida para reprodução e compatibilidade |

`experimental` continua sendo alias de `modern`; `current` é alias de `legacy`. O perfil de vento é separado: o gerador direto mantém `legacy` como padrão para preservar os sinais aprovados, enquanto a produção usa o candidato `modern`.

A chuva moderna combina fundo distante compartilhado e microcontatos densos. As superfícies usam ruído amortecido em bandas largas. O trovão aproxima fontes distribuídas, distância, perda de agudos e reflexões. O vento usa turbulência e rajadas irregulares. São sínteses perceptivas, sem gravações de campo ou simulação calibrada de um microfone específico.

Cada camada tem um gerador aleatório independente. Reprodução exata exige a mesma receita, código e dependências. Os testes mantêm checksums dos sinais modernos e antigos.

## Produção contínua

`production.spec` resolve receitas e seeds; `production.stream` escreve incrementalmente; `production.quality` valida o WAV; `production.package` mantém proveniência, snapshot, artefatos e aprovação. `production.cli` oferece o fluxo de preview e master.

Produções modernas usam `rain.continuous.Scene`, com estados de filtros, envelopes, ruído, contatos, gotas e reflexões em `rain.state`. Trocar o buffer mantém o mesmo áudio. O modo anterior `crossfade` continua disponível e é o padrão para legacy. Receitas antigas sem o campo `continuity` permanecem nesse modo.

O gerador direto renderiza em memória. A produção conserva buffers e caudas ativas, com timeline global de clima e trovões. Não repete WAVs curtos. O preview é o início do master com fade final próprio.

## Qualidade e reprodução

O formato é estéreo, 48 kHz / PCM24; masters grandes usam RF64. A validação confere frames, canais, formato, tamanho, amostras finitas, headroom, pico, RMS e SHA256. True peak e LUFS ainda não são medidos.

O gerador só reduz picos acima de 0,8. A produção usa ganho fixo de 0,7 e proteção suave acima de 0,65. Ambos usam fades e não aumentam automaticamente cenas silenciosas. Masters de uma hora ou mais exigem preview salvo e aprovação explícita vinculada a seus hashes.

Pacotes incluem código, presets, dependências e receita em `metadata/source.zip`. Mudanças de código ou runtime são recusadas ao carregar uma produção. A reorganização preserva referências por SHA256; a migração do preview atual só registra nova proveniência após reprodução idêntica.
