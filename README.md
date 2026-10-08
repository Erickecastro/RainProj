# RainProj · MizuDrop

Motor procedural de ambientes de chuva, sem samples ou serviços externos. Exporta WAV estéreo, 48 kHz, PCM 24-bit e um JSON com seed, versão e parâmetros da geração.

## Versões de áudio

| Modelo | Identidade | Seleção | Pasta de saída |
|---|---|---|---|
| `modern` · v3 | Chuva, impactos e trovões aprovados na avaliação auditiva | Padrão | `output/modern/` |
| `legacy` · v2 | Síntese anterior, conservada para reprodução e comparação | `--synthesis legacy` | `output/legacy/` |

`experimental` é um alias de `modern`; `current` é um alias de `legacy`. Os comandos antigos continuam funcionando. A CLI e os novos JSONs usam os nomes canônicos `modern`/`legacy`. A versão do motor é registrada separadamente da família de síntese: a reorganização 3.2 preserva os sinais das versões anteriores.

## Instalação no Windows / PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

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
output/modern/car-rain_modern_60s_123.wav
output/legacy/car-rain_legacy_60s_123.wav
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

## Separação do código e dos presets

```text
rain/
  engine.py                 composição, validação e modificadores comuns
  models/
    modern/
      noise.py              campo de chuva aprovado
      surfaces.py           bandas largas de contato molhado
      thunder.py            trovão de fonte extensa
      wind.py               novo perfil de vento para avaliação
    legacy/
      noise.py              chuva clássica e detalhada anteriores
      surfaces.py           impactos modais anteriores
      thunder.py            trovões com envelopes de ruído anteriores
      drops.py              gotas originais do baseline
      wind.py               vento anterior, preservado
  noise.py, surfaces.py,
  thunder.py                interfaces de seleção e compatibilidade
  drops.py, events.py        agendamento e mixagem de eventos comuns
  filters.py, propagation.py filtros e propagação
  wind.py                   seleção independente de perfil de vento
  environments.py, mixer.py acústica e processamento final comuns
presets/
  modern/*.json             parâmetros da versão aprovada
  legacy/*.json             parâmetros da versão anterior
```

Para alterar o som novo, trabalhe em `rain/models/modern/` e `presets/modern/`. Para manter ou reproduzir o anterior, use `rain/models/legacy/` e `presets/legacy/`. Os agendadores e o processamento comum evitam duplicação da infraestrutura. As interfaces na raiz de `rain/` mantêm os imports antigos; os timbres ficam nas pastas de cada versão.

Na API Python:

```python
from rain.engine import render, load_preset

new_audio = render('car-rain', duration=60, seed=123, synthesis='modern')
old_audio = render('car-rain', duration=60, seed=123, synthesis='legacy')
new_settings = load_preset('car-rain', synthesis='modern')
old_settings = load_preset('car-rain', synthesis='legacy')
```

## Arquivos e comparações

```text
output/
  modern/
    samples/                ambientes aprovados da avaliação v3
    validation/             exportações técnicas do modelo aprovado
  legacy/
    baseline/               WAV do protótipo original
    tests/                  amostras iniciais da v1
    reference_v1/           código e WAVs de referência da v1
    reference_v2/           código anterior à revisão de realismo
    reference_v3_1/         código antes desta reorganização
  comparisons/
    v2/                     comparações históricas da versão anterior
    v3/
      legacy/               pares A_legacy da revisão de realismo
      modern/               pares B_modern aprovados
      LISTEN.md             instruções da comparação
      validation.json       formato e medidas dos arquivos
  reorganization.json       mapa dos caminhos antigos para os novos e hashes WAV
```

As amostras existentes foram movidas e seus caminhos nos relatórios atualizados. Os WAVs foram conferidos byte a byte por checksum durante a reorganização. Os metadados históricos mantêm os parâmetros originais, inclusive aliases de modelo quando usados naquela geração.

Os pares v3 de chuva, vidro, teto, madeira e trovão têm 30 segundos e RMS aproximado por ganho fixo de audição, com picos até 0,3. Os eventos de contato usam exatamente os mesmos tempos, tamanhos, velocidades, distâncias e pans nos dois lados. Os trovões começam em 2 s somente nos arquivos de comparação. No motor, os eventos permanecem aleatórios. O ganho de audição dos pares não é aplicado às exportações normais.

```powershell
python -m unittest discover -s tests -v
python tools/generate_comparisons.py       # referências legacy/v2
python tools/generate_realism_review.py    # pares legacy/modern da avaliação v3
```

`rain_baseline.py` continua sendo o protótipo original de 60 s/seed 42; a exportação dele agora vai para `output/legacy/baseline/`.

## Síntese aprovada e limites atuais

A chuva `field` combina um fundo distante compartilhado com contatos pequenos densos. As superfícies usam contatos curtos em bandas largas de ruído amortecido e espalhamento ocasional. O trovão usa uma fonte extensa aproximada, com chegadas determinadas pela distância, perda de agudos e reflexões procedurais. Vento e mudanças de intensidade usam variações aleatórias lentas, sem osciladores periódicos óbvios.

Os timbres foram aprovados para o projeto. A inspiração técnica inclui [modelos de partículas sonoras](https://www-sop.inria.fr/reves/Basilic/2012/VD12/soundParticles_aes.pdf) e [síntese de trovões](https://arxiv.org/abs/2204.08026). São aproximações perceptivas, sem calibração física completa nem simulação de um microfone específico.

O mixer só atenua se o pico passa de 0,8, aplica fades de 0,5 s e não aumenta automaticamente o volume de cenas silenciosas. O limite é de pico por sample; não é true peak ou LUFS.

O comando `rain_generator.py` continua renderizando em memória com float64. Para previews e conteúdos longos, a nova camada `produce.py` usa segmentos com escrita incremental, descrita abaixo. Novos materiais, FFmpeg, vídeo e publicação ficam para etapas posteriores.

## Vento moderno para avaliação

Os ambientes `forest`, `cabin` e `storm` já tinham vento. Agora existe também um perfil novo em `rain/models/modern/wind.py`: turbulência em bandas largas, rajadas irregulares, campo estéreo parcialmente compartilhado e folhagem. É um candidato procedural para audição; não é uma gravação de campo.

```powershell
python rain_generator.py --preset forest-rain --duration 60 --seed 42 --wind strong --wind-profile modern
python tools/generate_wind_review.py
```

Os pares de 30 s ficam em `output/comparisons/wind_v1/`. O gerador direto mantém `--wind-profile legacy` como padrão para preservar exatamente os timbres aprovados antes desta etapa. A produção usa `modern` por padrão e permite selecionar `legacy`. O perfil de vento é separado da família de chuva/contatos/trovão (`--synthesis`).

## Produções locais do MizuDrop

`production/` é uma camada acima do motor, sem substituir os presets. `spec.py` resolve controles pela mesma função usada no gerador; `stream.py` compõe segmentos e eventos; `quality.py` valida os WAVs; `package.py` registra arquivos, proveniência, sugestões de metadata e aprovação. `produce.py` oferece a CLI. A pipeline 1.1 usa o motor 3.4 e adiciona a cena contínua moderna em `rain/continuous.py`, com estados DSP em `rain/state.py`.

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
python produce.py --production "output/productions/ID-INFORMADO" --render --approve-preview
```

Essa aprovação explícita só vale para o checksum do preview e a configuração/código registrados. A renderização de uma hora ou mais é bloqueada sem preview e aprovação. Renders curtos podem usar `--render` diretamente. `--production` carrega a receita salva; controles de criação, como `--preset` e `--seed`, não alteram essa receita. Reexecutar um pacote reaproveita o WAV somente após revalidá-lo.

```text
output/productions/<preset>-<variation>-seed<seed>-<recipe-hash>/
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

As receitas modernas novas registram `continuity: continuous` e têm IDs diferentes das receitas anteriores. As receitas antigas sem esse campo continuam representando o modo crossfade; seus previews e snapshots são preservados. Para renderizar uma receita histórica sob seu código original, restaure o snapshot em um diretório separado. O gerador direto `rain_generator.py` mantém seus sinais aprovados e não muda automaticamente para a cena contínua.

Para avaliar a continuidade e gerar um preview novo:

```powershell
python tools/generate_continuity_review.py
python produce.py --preset forest --variation windy --durations 1h 3h 8h 10h --seed 42 --preview --continuity continuous
```

Os pares de avaliação ficam em `output/comparisons/continuity_v1/`, com 60 s, versões crossfade/contínua e ganho fixo de audição aproximando o RMS. Examine especialmente 20 s e 40 s, onde o caminho anterior troca de fonte. A avaliação auditiva complementa os testes de igualdade sample a sample entre leituras de tamanhos diferentes.

WAVs são stereo 48 kHz / PCM24. Masters acima do limite RIFF usam RF64 com extensão `.wav` (8 h ≈ 8,29 GB; 10 h ≈ 10,37 GB). A compatibilidade RF64 depende do player. A escrita usa arquivos `.partial.wav`; somente uma geração validada vira o arquivo final. O controle de qualidade confere duração por frames, canais, sample rate, subtype/container, tamanho, samples finitos, clipping/headroom, sample peak, RMS e SHA256. Não mede true peak ou LUFS. Samples NaN/Inf são rejeitados antes da codificação PCM.

A produção usa ganho fixo de 0,7 e uma proteção suave apenas acima de 0,65, limitada a pico 0,8; não aumenta automaticamente o volume. O número de samples atenuados fica na timeline. Os resultados de horas ainda precisam de uma escuta e avaliação longa; os testes desta etapa usam renders curtos e verificam o formato RF64 sem gerar vários GB.

## Git e arquivos de áudio

Os arquivos WAV e os snapshots ZIP são armazenados com Git LFS. Para obter uma cópia completa do projeto, com os áudios:

```powershell
git lfs install
git clone https://github.com/Erickecastro/RainProj.git
cd RainProj
git lfs pull
```

O ambiente `.venv` deve ser recriado localmente seguindo as instruções de instalação. Caches, credenciais locais e renders incompletos são ignorados. Os atributos Git preservam os bytes dos arquivos de código para manter os checksums de proveniência das produções.
