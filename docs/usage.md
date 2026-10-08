# Uso e produção

Instale o projeto com `python -m pip install -e .` antes de usar os comandos.

## Uso

```powershell
# Versão aprovada, selecionada por padrão:
python rain_generator.py --preset car-rain --duration 60 --seed 123

# Mesmos parâmetros, versão anterior:
python rain_generator.py --preset car-rain --duration 60 --seed 123 --synthesis legacy

python rain_generator.py `
    --preset cozy-bedroom --duration 60 `
    --intensity gentle --thunder distant --wind light --seed 31

python rain_generator.py `
    --preset forest-rain --duration 60 `
    --intensity heavy --thunder moderate --wind medium --seed 123

python rain_generator.py --preset wooden-cabin --duration 60 --wind light --seed 123

# Baseline da primeira versão modular:
python rain_generator.py --preset gentle-rain --duration 60 --synthesis legacy --seed 123
```

Os arquivos recebem o modelo no nome e na pasta, por exemplo:

```text
var/renders/modern/car-rain_modern_60s_123.wav
var/renders/legacy/car-rain_legacy_60s_123.wav
```

`--output` permite escolher outro caminho explicitamente. Executar novamente o mesmo destino substitui o WAV e seu JSON.

| Parâmetro | Valores / comportamento |
|---|---|
| `--preset` | Ambiente; padrão `gentle-rain`. |
| `--duration` | Segundos positivos e finitos; padrão 60. Arredonda ao sample mais próximo. |
| `--synthesis` | `modern` (padrão), `legacy`; aceita os aliases anteriores. |
| `--intensity` | `gentle`, `medium`, `heavy`; altera ganho, espectro, densidade de gotas/microimpactos e variação. Sem opção, usa o preset da versão selecionada. |
| `--thunder` | `none`, `distant`, `moderate`, `storm`; sem opção, usa o preset. |
| `--wind` | `none`, `light`, `medium`, `strong`; sem opção, usa o preset. |
| `--texture` | `classic`, `detailed`, `field`; substitui explicitamente apenas a chuva contínua. |
| `--seed` | Inteiro não negativo; sem opção, cria e mostra uma seed aleatória. |
| `--output` | Arquivo `.wav`; sem opção, grava na pasta da versão. |

`modern` usa a textura `field` e contatos amortecidos. `legacy` usa as texturas e impactos dos presets antigos. `--texture` permite uma comparação intencional entre texturas sem trocar as demais camadas. Os novos JSONs registram `synthesis`, `synthesis_version`, versão do motor, configurações efetivas, eventos de trovão, contagem de impactos e pico/RMS.

Cada camada tem um RNG independente. A reprodução exige os mesmos parâmetros, família de síntese, código e dependências. As seeds continuam preservando os sinais aprovados e os antigos, com testes de checksum nas dependências atuais.

## Ambientes disponíveis

| Ambiente | Alias curto | Características |
|---|---|---|
| `gentle-rain` | `gentle-rain` | Chuva suave, estéreo coerente e poucas gotas. Em legacy, preserva o baseline modular original. |
| `rain-window` | `window` | Vidro próximo e chuva externa ao fundo. |
| `cozy-bedroom` | `bedroom` | Chuva abafada, vidro discreto e interior muito sutil. |
| `forest-rain` | `forest` | Folhas, distâncias variadas, vento e folhagem baixos. |
| `car-rain` | `car` | Teto e vidros separados, com acústica de cabine. |
| `wooden-cabin` | `cabin` | Madeira, vidro ocasional e chuva além das paredes. |
| `storm` | `storm` | Chuva mais densa, vento e trovões por padrão. |

Só `storm` habilita trovões por padrão. A versão escolhida define como cada componente é sintetizado; o preset define o local e os valores padrão do clima. Os seis ambientes fundamentais continuam sendo o escopo desta etapa.


## Produções locais do MizuDrop

`src/production/` é uma camada acima do motor, sem substituir os presets. `spec.py` resolve controles pela mesma função usada no gerador; `stream.py` compõe segmentos e eventos; `quality.py` valida os WAVs; `package.py` registra arquivos, proveniência, sugestões de metadata e aprovação. `produce.py` oferece a CLI. A pipeline 1.1 usa o motor 3.4 e adiciona a cena contínua moderna em `src/rain/continuous.py`, com estados DSP em `src/rain/state.py`.

Para gerar somente os previews pedidos (180 s por padrão):

```powershell
python produce.py --preset bedroom --durations 1h 3h 8h --variations gentle distant-thunder heavy --seed 839241
python produce.py --preset forest --variation windy --durations 1h 3h 8h 10h --seed 42 --preview
```

As variações disponíveis são `gentle`, `medium`, `heavy`, `distant-thunder`, `storm`, `deep-sleep` e `windy`. Intensidades mudam densidade, brilho e dinâmica; deep-sleep também suaviza impactos e desloca suas distâncias. Vento e trovões são controles independentes. Somente as variações explicitamente pedidas são preparadas.

Para testes curtos, segundos e minutos são aceitos; `--plan` grava apenas a definição:

```powershell
python produce.py --preset cabin --variation heavy --durations 30s 2m --preview-duration 30s --seed 42
python produce.py --preset forest --variation windy --durations 10h --plan --seed 42
```

O comando informa o diretório e ID exatos do pacote. Ouça seu preview antes de gerar um master de horas. Depois, use o diretório ou ID salvo:

```powershell
python produce.py --production "var/productions/ID-INFORMADO" --render --approve-preview
```

Essa aprovação explícita só vale para o checksum do preview e a configuração/código registrados. A renderização de uma hora ou mais é bloqueada sem preview e aprovação. Renders curtos podem usar `--render` diretamente. `--production` carrega a receita salva; controles de criação, como `--preset` e `--seed`, não alteram essa receita. Reexecutar um pacote reaproveita o WAV somente após revalidá-lo.

```text
var/productions/<preset>-<variation>-seed<seed>-<recipe-hash>/
  previews/preview_180s.wav
  audio/master.wav                 um único master da maior duração
  metadata/recipe.json             configuração resolvida e seeds
  metadata/suggestions.json        títulos, descrições e edições de duração
  metadata/preview_timeline.json   seeds por segmento, tempo e seeds de trovões
  metadata/master_timeline.json    timeline do master, quando gerado
  metadata/source.zip              snapshot de código/presets/requirements/receita
  manifest.json                    estado, QC, checksums e aprovação
```

Um pedido `1h 3h 8h 10h` cria um único master de 10 h por variação. As edições menores são cues de início/duração sobre esse master e um fade de saída a aplicar numa exportação futura. Não são WAVs menores já exportados. As sugestões de metadata e os cues preparam a integração futura com FFmpeg; vídeo e publicação não estão implementados.

O modo padrão das produções modernas é `--continuity continuous`. A cena conserva filtros, envelopes, streams aleatórios, microimpactos, gotas, tom de sala e reflexões ao longo de todo o render. O tamanho padrão de segmento é 20 s e controla os buffers de escrita. Trocar esse tamanho mantém o mesmo áudio: os segmentos não recebem novas seeds, não normalizam seu volume e não precisam de crossfades. Os modelos de contato são compartilhados com o motor aprovado. O vento moderno usa uma calibração fixa pela energia da resposta dos filtros, substituindo a medição de desvio padrão por segmento.

`--continuity crossfade` mantém o caminho anterior, com seeds derivadas por segmento e sobreposição de potência igual. Esse modo continua sendo o padrão para a família `legacy`; as texturas clássica/detalhada ainda não possuem um renderizador com estado persistente. O vento `legacy` pode ser usado na cena contínua de chuva moderna. `--crossfade` só é aplicado no modo crossfade.

Nenhum WAV curto é repetido. Intensidade lenta e trovões usam uma timeline global nos dois modos, e caudas de trovão atravessam os segmentos sem reiniciar. O áudio e os buffers DSP ficam limitados à duração do segmento e às caudas ativas; os dados de timeline crescem com a duração. Os estados são mantidos durante a geração; retomada de processos interrompidos continua sendo uma etapa futura.

O preview reproduz o início do master com a mesma configuração e seeds, exceto pelo fade final de 0,5 s. Eventos continuam aleatórios: um preview curto de `distant-thunder` pode não conter trovões. Seeds derivadas, configuração resolvida, versões, runtime e hashes do código são registrados. Reproduzir exige o mesmo código e dependências; alterações são detectadas e recusadas. O snapshot serve para restaurar esse ambiente separadamente, não para executar código automaticamente.

As receitas modernas novas registram `continuity: continuous` e têm IDs diferentes das receitas anteriores. As receitas antigas sem esse campo continuam representando o modo crossfade; seus previews e snapshots históricos permanecem recuperáveis no Git. Para renderizar uma receita histórica sob seu código original, restaure o snapshot em um diretório separado. O gerador direto `rain_generator.py` mantém seus sinais aprovados e não muda automaticamente para a cena contínua.

Para avaliar a continuidade e gerar um preview novo:

```powershell
python scripts/reviews/continuity.py
python produce.py --preset forest --variation windy --durations 1h 3h 8h 10h --seed 42 --preview --continuity continuous
```

Os pares de avaliação ficam em `var/reviews/continuity/`, com 60 s, versões crossfade/contínua e ganho fixo de audição aproximando o RMS. Examine especialmente 20 s e 40 s, onde o caminho anterior troca de fonte. A avaliação auditiva complementa os testes de igualdade sample a sample entre leituras de tamanhos diferentes.

WAVs são stereo 48 kHz / PCM24. Masters acima do limite RIFF usam RF64 com extensão `.wav` (8 h ≈ 8,29 GB; 10 h ≈ 10,37 GB). A compatibilidade RF64 depende do player. A escrita usa arquivos `.partial.wav`; somente uma geração validada vira o arquivo final. O controle de qualidade confere duração por frames, canais, sample rate, subtype/container, tamanho, samples finitos, clipping/headroom, sample peak, RMS e SHA256. Não mede true peak ou LUFS. Samples NaN/Inf são rejeitados antes da codificação PCM.

A produção usa ganho fixo de 0,7 e uma proteção suave apenas acima de 0,65, limitada a pico 0,8; não aumenta automaticamente o volume. O número de samples atenuados fica na timeline. Os resultados de horas ainda precisam de uma escuta e avaliação longa; os testes desta etapa usam renders curtos e verificam o formato RF64 sem gerar vários GB.


## Receitas versionadas

`productions/` contém somente receitas JSON resolvidas. Pacotes, previews e masters vão para `var/productions/`.

```powershell
python produce.py --recipe productions/forest-windy.json --preview
```

`--recipe` e `--production` são alternativas. Controles de criação, como seed, preset e durações, não alteram uma receita carregada. O pacote continua registrando código, dependências e aprovação do preview.
