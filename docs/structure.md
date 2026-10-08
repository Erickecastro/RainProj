# Organização dos arquivos

| Diretório | Conteúdo | Git |
|---|---|---|
| `src/rain/` | Motor, CLI, modelos e presets por família | Versionado |
| `src/production/` | Pipeline e CLI de produção | Versionado |
| `assets/audio/` | Referências para escuta, metadados e catálogo | WAVs em LFS |
| `productions/` | Receitas resolvidas | JSON versionado |
| `scripts/reviews/` | Avaliações atuais de vento e continuidade | Versionado |
| `tests/fixtures/` | Checksums e receita histórica de regressão | Versionado |
| `docs/` | Documentação detalhada | Versionado |
| `var/renders/` | Gerações diretas, separadas por modern/legacy | Ignorado |
| `var/reviews/` | Comparações e relatórios gerados | Ignorado |
| `var/productions/` | Pacotes, previews, masters e snapshots locais | Ignorado |

`var/` é criado sob a raiz do checkout mesmo ao executar de outro diretório. `--output` e `--output-root` permitem destinos explícitos. Uma instalação por wheel usa o diretório corrente como workspace de saída. A produção com snapshots de código deve ser executada a partir de um checkout instalado em modo editável.

## Referências e gerações

Adicione ao catálogo somente arquivos escolhidos como referência. Mantenha metadados ao lado do WAV e registre status e SHA256 em `assets/audio/catalog.json`. O vento isolado é candidato; chuva, superfícies, trovões e os três ambientes estão aprovados. Ganhos fixos de audição dos componentes não são usados nos masters.

Comparações novas vão para `var/reviews/`. Um pacote agrupa `manifest.json`, `previews/`, `audio/` e `metadata/`. Para compartilhar ou arquivar, copie a pasta inteira: ela contém receita, proveniência, snapshot e hashes. A receita isolada permite criar um pacote sob o código atual, mas não restaura um runtime histórico.

## Limpeza realizada

Foram retirados WAVs de smoke tests, pares antigos, referências duplicadas, previews substituídos, backups ZIP anteriores, relatórios obsoletos, o protótipo `rain_baseline.py` e os geradores históricos v2/v3. O motor legacy continua necessário para compatibilidade e testes.

Foi criado um checkpoint local antes da reorganização. O Git conserva os arquivos versionados antigos; a limpeza não reescreve o histórico nem apaga objetos LFS. A árvore ativa diminui sem eliminar o armazenamento histórico.

Para recuperar uma etapa anterior num checkout separado:

```powershell
git log --oneline
git worktree add ..\RainProj-historico <COMMIT>
git -C ..\RainProj-historico lfs pull
```

Use a instalação e os comandos daquela versão no checkout histórico.
