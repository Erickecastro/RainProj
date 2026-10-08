# Referências de áudio

Seleção atual para escuta: estéreo, 48 kHz / PCM24, 30 segundos. Os arquivos mantêm os bytes das avaliações originais. Cada WAV tem um JSON; o [catálogo](catalog.json) registra caminhos, status e SHA256. O motor não lê esses arquivos para sintetizar.

## Ambientes aprovados

- [Chuva na janela](ambiences/window.wav)
- [Chuva dentro do carro](ambiences/car.wav)
- [Chuva na cabana](ambiences/cabin.wav)

## Componentes aprovados

- [Chuva isolada](components/rain.wav)
- [Vidro](components/glass.wav)
- [Teto do carro](components/car-roof.wav)
- [Madeira](components/wood.wav)
- [Trovão distante](components/thunder-distant.wav)
- [Trovão moderado](components/thunder-moderate.wav)

Os componentes usam ganho fixo de audição; os trovões começam em 2 segundos nessas referências. Ganhos e agendamento dos renders normais são definidos pela receita.

## Candidato

- [Vento moderno isolado](components/wind.wav)

Ouça a cena contínua de chuva e vento no preview local `var/productions/forest-windy-seed42-6d7a77676f/previews/preview_180s.wav`, ou gere-o com a [receita de floresta](../../productions/forest-windy.json).
