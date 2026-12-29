# Campanha de validação consolidada — v0.5.0

O objetivo é completar os testes do projeto sem reconstrução dos modelos.

## Evidência e confiabilidade

A campanha pode reutilizar `run_results_financial_validation.json` e
`run_results_financial_retry.json`, atualmente preservados em
`commerce_transform/target`. O último status por unique_id prevalece,
inclusive em caso de erro. Somente PASS é aprovação. O identificador deve
continuar presente no manifesto atual.

Como não foram preservados os manifestos originais associados a essas
duas execuções, a reutilização não comprova a identidade histórica das
definições. Ela exige assumir que os testes, suas dependências e os dados
correspondentes permaneceram inalterados. A opção
`--reuse-financial-evidence` torna essa decisão explícita. Sem essa opção,
uma campanha nova valida todos os testes novamente.

A campanha atual preserva o manifesto de referência e as evidências
anteriores, verifica cada seleção com dbt ls e executa dbt test em grupos.
Os novos resultados são arquivados com o manifesto da mesma invocation_id
e a lista dos testes selecionados. O runner interrompe caso a seleção
não seja exata, o código/manifesto mude ou um grupo tenha falhas. Os grupos
arquivados com PASS são mantidos para retomada. Não execute ingestões,
outros comandos dbt ou alterações nos dados/modelos durante a campanha.

## PowerShell (na raiz do repositório)

Primeiro, verifique o runner:

```powershell
python -m pytest .\tests\test_quality_validation_runner.py -v
python .\reporting\validate_quality.py --reuse-financial-evidence
```

Depois, execute os pendentes:

```powershell
python .\reporting\validate_quality.py --execute --reuse-financial-evidence --threads 2 --chunk-size 40
```

Caso ocorra falha, investigue a causa antes de repetir o mesmo comando.
Pode alterar `--threads` para 1 ou reduzir a quantidade de testes por grupo;
não altere o nome da sessão nem o código dbt para retomar a mesma campanha.
Se houver mudança das definições ou dos dados, a evidência existente precisa
ser reavaliada; não use a mesma campanha para versões diferentes.

As evidências e o progresso ficam em:

```
commerce_transform/target/quality_evidence_v05/
    session.json
    manifest_reference.json
    legacy/
    runs/
    progress.json
```

Não executar `dbt clean` nem apagar `target` durante a campanha.
Os artefatos de execução permanecem locais, fora do código versionado.
A etapa seguinte irá verificar a presença das relações dos 28 modelos
e produzir a apresentação consolidada do painel Qualidade. Não se afirma
que houve um build completo ou que os modelos foram reconstruídos nesta
campanha.

Validação local da preparação: 4 testes unitários e uma campanha simulada
com erro e retomada, usando um executável dbt simulado. O dbt e PostgreSQL
reais precisam ser executados no computador do projeto.
