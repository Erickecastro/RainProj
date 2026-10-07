# Previews MizuDrop ? primeira etapa

Ambos t?m 180 segundos, stereo 48 kHz e PCM24. Nenhum master de horas foi renderizado.

- [Floresta + vento moderno](forest-windy-seed42-fde5ccf37c/previews/preview_180s.wav): nova varia??o windy, vento e folhagem procedurais com chuva aprovada.
- [Quarto + trov?es distantes](bedroom-distant-thunder-seed42-9eb8a50c8d/previews/preview_180s.wav): ambiente de quarto aprovado; eventos em aproximadamente 4,5 s e 106,2 s.

T?tulos, descri??es, dura??es planejadas, seeds, snapshots e QC est?o em cada pacote. Os picos e RMS medidos est?o nos manifests; os previews preservam o ganho confort?vel da produ??o.

Depois de ouvir e escolher, para gerar somente o master escolhido:

```powershell
python produce.py --production "output/productions/forest-windy-seed42-fde5ccf37c" --render --approve-preview
```

Essa produ??o prev? um ?nico master de 10 h; as edi??es de 1 h, 3 h e 8 h s?o cues desse master. O pacote do quarto prev? um master de 8 h. O comando acima ? apenas uma instru??o e n?o foi executado.

A compara??o de vento isolado e com floresta est? em [wind_v1](../comparisons/wind_v1/LISTEN.md).
