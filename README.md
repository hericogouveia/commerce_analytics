# Commerce Analytics

Projeto de portfólio de engenharia de dados e analytics de ponta a ponta, com dados comerciais Contoso, uma carteira financeira simulada e uma aplicação web própria. A versão **v0.5.0** amplia a cobertura histórica para quase dez anos, preserva a rastreabilidade por lote e estabelece a base para a próxima etapa de ciência de dados.

## Resultados da versão v0.5.0

| Indicador | Resultado |
|---|---:|
| Pedidos | 9.887.613 |
| Itens de pedidos | 23.719.935 |
| Clientes com pedidos | 1.346.304 |
| Período comercial | 18/05/2016 a 31/12/2025 |
| Meses representados | 116 |
| Parcelas financeiras simuladas | 30.382.029 |
| Movimentações financeiras simuladas | 32.029.025 |
| Lotes financeiros reconciliados | 13 |
| Modelos dbt disponíveis | 28 |
| Testes dbt aprovados na campanha consolidada | 487/487 |

A carga comercial foi reconciliada com os totais dos arquivos de origem. A carteira financeira V2 cobre todos os pedidos carregados e utiliza o corte fixo de 31/12/2025. Os indicadores de negócio abaixo pertencem a esse cenário analítico, não a uma operação empresarial real.

## Stack tecnológica

- **Python 3.12** — ingestão, simulação financeira, auditoria e API.
- **PostgreSQL 17 / Docker Compose** — armazenamento relacional.
- **dbt Core** — transformações SQL, modelagem dimensional, documentação e testes.
- **FastAPI / HTML / CSS / JavaScript** — aplicação analítica web.
- **pytest, Git e GitHub** — testes da aplicação e versionamento.

## Arquitetura

```text
Contoso CSV
    |
    v
Ingestão por lotes e checkpoints (Python / COPY)
    |
    v
Bronze: raw
    |
    v
Silver / Gold comercial (dbt)
    |
    +--> Simulador financeiro V2 --> Bronze: raw_finance_v2
    |                                    |
    |                                    v
    |                            Silver financeiro
    |                                    |
    +------------------------------------+
                                         v
                         Gold: dimensões, fatos e marts
                                         |
                         FastAPI + dashboard HTML
```

As fontes financeiras V1 permanecem separadas em `raw`; os modelos financeiros ativos usam `raw_finance_v2`. A ingestão de pagamentos V2 possui transações por lote, controle de execução, verificação da versão do gerador e prevenção de inserções duplicadas. A posição mensal utiliza um intermediate incremental por lote: os lotes já processados são ignorados, sem expandir todas as parcelas em todos os meses.

## Modelagem analítica

- **Staging:** padronização de tipos, chaves e metadados de ingestão.
- **Intermediate:** enriquecimento de itens, agregação de pagamentos, conciliação de parcelas e posições mensais por lote.
- **Gold:** dimensões de cliente, produto, loja, moeda e calendário; fatos de pedidos, itens, parcelas e movimentações; marts destinados à API.

| Mart | Granularidade analítica | Registros |
|---|---|---:|
| `mart_sales_summary` | Resumo comercial | 216.563 |
| `mart_sales_product_summary` | Resumo comercial por produto | 7.562.806 |
| `mart_cash_flow_daily` | Fluxo de caixa diário | 663.041 |
| `mart_receivables_summary` | Posição de recebíveis no corte | 826 |
| `mart_receivables_monthly_snapshot` | Posições mensais de recebíveis | 95.526 |

O mart histórico contempla 116 fechamentos mensais, de 31/05/2016 a 31/12/2025. O último fechamento foi reconciliado com a posição financeira atual. O intermediate `int_receivables_monthly_by_batch` agrega 281.309 registros antes da consolidação Gold.

### Indicadores comerciais e financeiros

| Métrica | USD |
|---|---:|
| Receita líquida comercial | 23.204.619.859,63 |
| Valor a pagar da carteira (câmbio do pedido) | 23.181.464.174,32 |
| Recebimentos líquidos (câmbio do pedido) | 20.352.476.788,26 |
| Recebimentos líquidos (câmbio da movimentação) | 20.346.192.295,15 |
| Diferença cambial entre as duas bases de recebimento | -6.284.493,11 |
| Saldo em aberto (câmbio de 31/12/2025) | 2.767.707.949,68 |
| Saldo vencido (câmbio de 31/12/2025) | 2.341.482.191,35 |

Há 4.864.505 parcelas vencidas no último fechamento. A conversão considera taxas de unidades da moeda local por USD. A análise distingue a data do pedido, a data da movimentação e a data de referência da carteira. Valores em moedas locais distintas não são aditivos. Saldos de fechamentos sucessivos são posições, não fluxos: não devem ser somados ao longo do tempo.

## Aplicação analítica

A camada de apresentação consulta os marts do PostgreSQL por meio da API, sem depender do Power BI.

- **Visão executiva:** indicadores consolidados e evolução de vendas e caixa.
- **Comercial:** receita, margem, volume, ticket, mercados, lojas e produtos.
- **Financeiro:** recebimentos, estornos, meios de pagamento e efeito cambial.
- **Recebíveis:** posição por fechamento mensal, aging, situação de liquidação, mercados e evolução histórica.
- **Qualidade de dados:** modelos disponíveis, evidências de testes e reconciliação de lotes.

Com o banco preparado e a venv ativa, execute na raiz:

```powershell
python -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

- Dashboard: <http://127.0.0.1:8000/dashboard/>
- Documentação interativa: <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/health>

## Qualidade e rastreabilidade

| Verificação | Resultado |
|---|---:|
| Relações de modelos conferidas no catálogo | 28 |
| Testes com evidência de aprovação | 487 |
| Evidências anteriores reutilizadas | 276 |
| Novos testes aprovados | 211 |
| Execuções com evidências | 8 |
| Lotes reconciliados nas fatos V2 | 13 |
| Testes pendentes | 0 |

Os testes abrangem unicidade, preenchimento, integridade referencial, regras de domínio, consistência monetária, cobertura cambial e reconciliações de fatos, marts, lotes e posições históricas.

**Importante:** a v0.5.0 teve uma campanha consolidada de validação, não um único `dbt build` completo. Os 487 testes distintos foram aprovados nas execuções preservadas. As 276 evidências reaproveitadas foram vinculadas pelo identificador do teste e pelo status, sob a premissa de que as definições, dependências e dados relevantes permaneceram inalterados; os manifestos originais dessas execuções não estavam disponíveis. Os 211 testes restantes foram executados com manifesto correspondente. O relatório não representa 515 operações de build: são 28 modelos conferidos e 487 testes com evidência.

O resumo versionado está em [reporting/quality_summary.json](reporting/quality_summary.json). Os artefatos detalhados de execução ficam em `commerce_transform/target/`, fora do Git. Testes Python e de integração da API complementam a validação SQL.

```powershell
python -m pytest .\tests -v
```

Para uma nova campanha sem reaproveitar evidências antigas:

```powershell
python .\reporting\validate_quality.py --execute --threads 2 --chunk-size 40 --session quality_evidence_fresh
python .\reporting\export_quality_consolidated.py --session quality_evidence_fresh
```

Use um nome de sessão novo para cada nova versão dos dados ou modelos. Não execute ingestões, outras operações dbt ou alterações nos modelos durante a campanha. Veja [validação consolidada](reporting/README_quality_validation.md) e [exportação de qualidade](reporting/README_quality_consolidated.md).

## Reprodução do ambiente

Os arquivos de origem e o banco não são distribuídos no repositório. Utilize uma distribuição Contoso compatível com os CSVs esperados em `data/contoso/`. Os resultados publicados correspondem à base completa de 9.887.613 pedidos, não a uma amostra. A reconstrução integral exige espaço em disco, memória e tempo de processamento consideráveis.

### 1. Ambiente local

```powershell
git clone https://github.com/hericogouveia/commerce_analytics.git
cd commerce_analytics
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Preencha o `.env` com credenciais do seu ambiente. O PostgreSQL do Compose está vinculado a `127.0.0.1:5433`. Configure a conta de administração, a de ingestão e a de transformação/consulta. O arquivo [config/profiles.yml](config/profiles.yml) usa variáveis de ambiente; disponibilize as variáveis necessárias ao dbt no processo que o executará.

```powershell
docker compose up -d
```

Em um banco novo, crie o schema `raw` e execute [ingestion/create_raw_tables.sql](ingestion/create_raw_tables.sql) com a conta administrativa. Conceda à conta de ingestão as permissões necessárias de leitura e escrita nas tabelas Bronze; à conta dbt, acesso de leitura às fontes e permissão de criação e gestão dos schemas de destino. O provisionamento de papéis e permissões do banco é um pré-requisito administrativo, não uma função automatizada do Docker Compose deste projeto.

### 2. Carga comercial inicial

Com os CSVs disponíveis e as tabelas vazias:

```powershell
foreach ($table in @("customer", "product", "store", "date")) {
    python .\ingestion\load_data.py --table $table
    if ($LASTEXITCODE -ne 0) { throw "Falha na carga de $table" }
}
python .\ingestion\load_currencyexchange.py
```

O carregador de pedidos usa checkpoints e lotes sequenciais. A divisão da carga utilizada nesta versão foi:

```powershell
$limits = @(10000, 90000, 500000) + @(1000000) * 9 + @(287613)
for ($i = 0; $i -lt $limits.Count; $i++) {
    python .\ingestion\load_orders.py --batch ($i + 1) --limit $limits[$i]
    if ($LASTEXITCODE -ne 0) { throw "Falha no lote comercial" }
}
```

Para uma fonte diferente, adapte os limites à quantidade de pedidos. A carga comercial precisa estar completa e reconciliada antes da geração financeira.

Construa os modelos comerciais, um por vez no banco local:

```powershell
dbt run --project-dir .\commerce_transform --profiles-dir .\config --select "path:models/staging/contoso" int_order_items__enriched dim_currency dim_customer dim_date dim_product dim_store fct_order_items fct_orders mart_sales_summary mart_sales_product_summary --threads 1
```

### 3. Carga financeira V2

Somente execute após validar a camada comercial.

```powershell
python -m ingestion.setup_financial_v2
foreach ($batch in 1..13) {
    python -m ingestion.load_payments_v2 --batch $batch --as-of 2025-12-31
    if ($LASTEXITCODE -ne 0) { throw "Falha no lote financeiro $batch" }
}
python -m ingestion.audit_financial_v2
```

O número de lotes deve corresponder aos lotes comerciais carregados. A carga é determinística e idempotente para um mesmo cenário. Não altere o gerador, os arquivos de origem, o corte ou as fatos comerciais durante a ingestão.

```powershell
dbt run --project-dir .\commerce_transform --profiles-dir .\config --select "path:models/staging/commerce" int_payments__by_installment int_payment_installments__reconciled --threads 1
dbt run --project-dir .\commerce_transform --profiles-dir .\config --select fct_payments fct_payment_installments --threads 1
dbt run --project-dir .\commerce_transform --profiles-dir .\config --select mart_cash_flow_daily mart_receivables_summary --threads 1
```

Para os fechamentos históricos, processe separadamente cada lote, sem full-refresh:

```powershell
foreach ($batch in 1..13) {
    dbt run --project-dir .\commerce_transform --profiles-dir .\config --select int_receivables_monthly_by_batch --vars "receivables_snapshot_batch: $batch" --threads 1
    if ($LASTEXITCODE -ne 0) { throw "Falha no histórico do lote $batch" }
}
dbt run --project-dir .\commerce_transform --profiles-dir .\config --select mart_receivables_monthly_snapshot --threads 1
```

Valide cada etapa antes da seguinte e execute a campanha de qualidade descrita acima. Use seleções específicas para manutenção. Não há necessidade de recriar as fatos completas para servir o dashboard. A estratégia incremental histórica pressupõe lotes imutáveis e corte fixo; não é uma solução pronta para pagamentos tardios ou mudança de corte.

Documentação técnica complementar:

- [Simulador financeiro V2](ingestion/README_financial_v2.md)
- [Ingestão financeira V2](ingestion/README_financial_ingestion_v2.md)
- [Algoritmo de posições mensais](commerce_transform/README_receivables_history.md)
- [Mart histórico de recebíveis](commerce_transform/README_receivables_monthly_mart.md)
- [Dashboard histórico](frontend/README_receivables_history.md)

## Limitações e uso responsável dos dados

- A base Contoso é utilizada como cenário de estudo.
- Parcelas, recebimentos, estornos e comportamento de pagamento são **sintéticos**, gerados a partir de regras e probabilidades, e não observações de uma carteira real.
- O simulador V2 usa perfis latentes de comportamento e faixas de valor dos pedidos. Os perfis internos do simulador não devem ser usados como variáveis explicativas de modelos de risco.
- Os três meios de pagamento são atribuídos com probabilidade uniforme; participações próximas de um terço são consequência dessa hipótese, não evidência empírica.
- Não foram modeladas integralmente renegociações e baixas por perdas.
- O horizonte comercial permite estudar sazonalidade; o primeiro mês de 2016 é parcial. Validações preditivas devem respeitar a ordem temporal e evitar vazamento de informação. A avaliação de modelos financeiros será limitada ao cenário sintético.

## Estrutura do projeto

```text
commerce_analytics/
├── api/                    # FastAPI, conexão e endpoints
├── commerce_transform/     # Modelos, documentação e testes dbt
├── config/                 # Perfil dbt
├── frontend/               # Dashboard HTML, CSS e JavaScript
├── ingestion/              # Cargas, geradores, auditorias e checkpoints
├── reporting/              # Relatórios e campanha de qualidade
├── tests/                  # Testes Python e API
├── .env.example            # Modelo de configuração, sem segredos
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Roadmap

- [x] **v0.1.0** — Infraestrutura, ingestão inicial e staging financeiro.
- [x] **v0.2.0** — Modelagem dimensional financeira e conciliação.
- [x] **v0.3.0** — Conversão cambial, marts e qualidade.
- [x] **v0.4.0** — FastAPI e dashboard HTML.
- [x] **v0.5.0** — Expansão histórica, carteira financeira V2, posições mensais e validação consolidada.
- [ ] **v0.6.0** — Ciência de dados: exploração histórica, sazonalidade, previsões e avaliação de modelos.

## Autor

Hérico Gouveia — Profissional de Dados, bacharel em Estatística pela UFPB e graduado em Análise e Desenvolvimento de Sistemas pela Estácio.
