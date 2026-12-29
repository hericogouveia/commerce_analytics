# Relatório de qualidade consolidado — v0.5.0

O exportador original `export_quality.py` continua destinado a um build
integral. Para a campanha de testes seletiva, use
`export_quality_consolidated.py`. A campanha completa é lida em
`commerce_transform/target/quality_evidence_v05/`; não repetimos os testes.

O exportador revalida a identidade atual do projeto e dos arquivos de
evidência, reconstrói o último status de cada teste e exige PASS em todos.
A presença e o tipo físico das relações dos modelos são conferidos no
catálogo do PostgreSQL. Incremental é uma estratégia dbt cuja relação física
é uma tabela. Não atribuímos tempo de build ou status de execução aos
modelos, pois não foram reconstruídos nesta campanha.

As aprovações financeiras anteriores, preservadas sem o manifesto histórico
pareado, são classificadas separadamente de aprovações com artefatos pareados.
O reaproveitamento pressupõe definições, dependências e dados inalterados.
Não significa que os dados de uma carga posterior já estejam validados.

A reconciliação dos lotes consulta as fatos financeiras V2 uma vez durante a
exportação, comparando contagens com o controle de ingestão. O resumo guarda
a data da conferência e os resultados. Com schema_version=2, a API
`/api/qualidade/lotes` retorna essa posição exportada, sem repetir as consultas
pesadas ao abrir o dashboard. Esse controle não é em tempo real.
Após nova carga ou modificações, execute nova validação e exportação.

## Execução

Depois de aplicar o patch, na raiz do repositório e com a .venv ativa:

```powershell
python -m pytest .\tests\test_quality_consolidated_export.py -v
python .\reporting\export_quality_consolidated.py
```

Somente se todas as verificações forem aprovadas será substituído
`reporting/quality_summary.json`. O arquivo mantém:

- Quantidade de modelos disponíveis e materializações verificadas.
- Testes aprovados, tipos, origens e invocações.
- `validation_success` referente à validação consolidada.
- `build_success: null`, pois não houve build integral nesta campanha.
- Resultados de reconciliação dos lotes, com data de conferência.

Os manifestos e run_results brutos ficam em target, fora do Git. O resumo
consolidado é o artefato compacto de apresentação. Não execute dbt clean
antes de concluir a exportação; preserve a campanha caso precise auditá-la.

## Validação da aplicação

```powershell
python -m pytest .\tests\test_api.py -k "quality_summary or batch_reconciliation" -v
```

Reinicie o FastAPI se necessário e atualize o navegador. A página Qualidade
exibe recursos conferidos, modelos disponíveis, origem das evidências e
execuções utilizadas. O relatório antigo continua suportado para builds
integrais. A checagem de modelos não substitui um novo build, e a campanha
não comprova a identidade das definições históricas sem manifestos pareados.
