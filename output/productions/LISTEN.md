# Previews MizuDrop

Os previews têm 180 segundos, stereo 48 kHz e PCM24. Nenhum master de horas foi renderizado.

## Cena contínua — pipeline 1.1

- [Floresta + vento com estados persistentes](forest-windy-seed42-6d7a77676f/previews/preview_180s.wav): nova produção contínua, sem reinício de filtros, envelopes ou eventos entre segmentos.
- [Comparação crossfade/contínuo de 60 s](../comparisons/continuity_v1/LISTEN.md): ganho fixo de audição aproximando o RMS; avalie especialmente 20 s e 40 s.

Essa produção prevê um único master de 10 h, com edições de 1 h, 3 h e 8 h. Após ouvir e escolher:

```powershell
python produce.py --production "output/productions/forest-windy-seed42-6d7a77676f" --render --approve-preview
```

## Avaliação inicial — pipeline 1.0

- [Floresta + vento moderno](forest-windy-seed42-fde5ccf37c/previews/preview_180s.wav): avaliação inicial da variação windy com chuva aprovada.
- [Quarto + trovões distantes](bedroom-distant-thunder-seed42-9eb8a50c8d/previews/preview_180s.wav): ambiente de quarto aprovado; eventos em aproximadamente 4,5 s e 106,2 s.

Os pacotes históricos foram preservados com seus snapshots. Para renderizá-los sob seu código original, restaure o snapshot em outro diretório; a pipeline atual verifica a proveniência e recusa substituir silenciosamente o motor histórico. O pacote histórico da floresta prevê 10 h; o do quarto, 8 h.

Títulos, descrições, durações planejadas, seeds, snapshots e QC estão em cada pacote. Os picos e RMS medidos estão nos manifests. Os previews preservam o ganho da produção; as comparações usam ganho de audição registrado separadamente.

A comparação de vento isolado e com floresta está em [wind_v1](../comparisons/wind_v1/LISTEN.md). Os comandos de renderização de horas são instruções e não foram executados nesta etapa.
