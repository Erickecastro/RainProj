# Organização dos áudios

- [modern/](modern/) — modelo aprovado v3; novas exportações padrão.
- [modern/samples/](modern/samples/) — janela, carro e cabana aprovados.
- [legacy/](legacy/) — modelo anterior v2, baseline e referências históricas.
- [comparisons/v3/LISTEN.md](comparisons/v3/LISTEN.md) — comparação A_legacy/B_modern.
- [comparisons/v2/](comparisons/v2/) — comparações da etapa anterior.
- [reorganization.json](reorganization.json) — caminhos antes/depois e hashes WAV.
- [comparisons/wind_v1/LISTEN.md](comparisons/wind_v1/LISTEN.md) — candidato de vento moderno e pares com o vento anterior.
- [productions/](productions/) — pacotes locais do MizuDrop: previews, manifest, metadata e master quando aprovado.

Gere versões novas com o comando normal. Use `--synthesis legacy` para a versão antiga.
Os aliases `experimental` e `current` continuam aceitos, como modern e legacy.

O novo perfil de vento é selecionado com `--wind-profile modern`. A CLI `produce.py` usa esse perfil por padrão, enquanto `rain_generator.py` preserva o perfil anterior por padrão. Os previews desta etapa estão em `productions/`; os WAVs aprovados anteriormente permanecem nas suas pastas.
