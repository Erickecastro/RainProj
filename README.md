# RainProj · MizuDrop

Ambientes procedurais de chuva, superfícies, trovões e vento. Exporta WAV estéreo a 48 kHz / PCM24 com seeds, parâmetros e verificações de qualidade. A síntese moderna aprovada é o padrão; o vento moderno continua como candidato para avaliação.

## Começar

Python 3.12 ou superior. No PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe rain_generator.py --preset car --duration 30 --seed 123
.\.venv\Scripts\python.exe produce.py --recipe productions/forest-windy.json --preview
```

O gerador salva em `var/renders/modern/`; a produção salva em `var/productions/`. Com o ambiente ativado, também estão disponíveis `rain-generate` e `rain-produce`. Os lançadores na raiz preservam os comandos anteriores.

## Estrutura

```text
src/
  rain/                  motor, modelos modern/legacy e presets por família
  production/            receitas, streaming, qualidade e pacotes de produção
assets/audio/
  ambiences/             janela, carro e cabana: referências aprovadas
  components/            chuva, superfícies, trovões e vento isolados
  catalog.json           identificação, status e SHA256 das referências
productions/             receitas JSON versionadas
scripts/reviews/         avaliações de vento e continuidade
tests/                   testes e fixtures de compatibilidade/checksums
docs/                    arquitetura, uso e regras de organização
var/                     renders, avaliações e pacotes gerados; ignorado pelo Git
```

As referências servem para escuta; o motor gera seus próprios sinais. Cada WAV tem metadados ao lado. Arquivos antigos e testes descartáveis foram removidos da árvore atual; versões registradas continuam recuperáveis no histórico Git.

## Documentação e escuta

- [Ouvir as referências atuais](assets/audio/README.md)
- [Comandos, variações e produções longas](docs/usage.md)
- [Arquitetura e síntese](docs/architecture.md)
- [Organização e recuperação do histórico](docs/structure.md)
- [Receita de floresta com vento](productions/forest-windy.json)

Para verificar:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Os WAVs de referência usam Git LFS. Após clonar, execute `git lfs install` e `git lfs pull`. Instale o ambiente local com o comando acima. Previews e masters novos ficam em `var/` e não entram automaticamente no repositório.
