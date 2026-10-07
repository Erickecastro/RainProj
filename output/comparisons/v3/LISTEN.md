# Comparação legacy × modern — v3 aprovada

Todos os pares têm 30 segundos, estéreo, 48 kHz e PCM 24-bit.

- `legacy/*_A_legacy.wav`: versões anteriores.
- `modern/*_B_modern.wav`: versões aprovadas, padrão de geração.
- `../../modern/samples/`: ambientes aprovados de janela, carro e cabana (07/08/09).

Ouça os pares 05/06 para trovões, 02/03/04 para vidro/teto/madeira e 01 para chuva.
O ganho fixo aproxima o RMS dos dois lados com picos até 0,3, sem compressão.
Esse ajuste só serve para audição; o motor mantém os ganhos dos ambientes.
Os contatos usam os mesmos tempos, tamanhos, velocidades, distâncias e posições em A/B.
Os trovões começam em 2 s apenas nesta comparação; na geração, são aleatórios.

A avaliação foi aprovada. O baseline permanece disponível com
`--preset gentle-rain --synthesis legacy`. As referências anteriores ficam em
`output/comparisons/v2/`. Os relatórios JSON apontam para os novos caminhos.
