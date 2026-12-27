# Commerce Analytics

Projeto de engenharia e análise de dados aplicado ao comércio, utilizando dados Contoso e movimentações financeiras simuladas.

## Objetivos

- Implementar um pipeline de dados de ponta a ponta.
- Organizar os dados em uma arquitetura Bronze, Silver e Gold.
- Aplicar modelagem dimensional para consumo analítico.
- Garantir qualidade, integridade e rastreabilidade dos dados.
- Construir uma base para análises comerciais e financeiras.

## Stack tecnológica

- Python
- PostgreSQL 17
- Docker Compose
- dbt Core
- Git

## Arquitetura

```text
Contoso Data + Simulação Financeira
                |
         Python / Ingestão
                |
          Bronze (raw)
                |
          dbt / Staging
                |
         Silver / Intermediate
                |
          Gold / Marts
                |
         Consumo Analítico
```

## Estrutura do projeto

```text
commerce_analytics/
├── commerce_transform/   # Transformações e testes dbt
├── config/               # Configuração de conexão
├── ingestion/            # Scripts de ingestão e geração
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── README.md
```

## Qualidade de dados

O projeto utiliza testes nativos e personalizados do dbt para validar:

- Unicidade de chaves simples e compostas.
- Campos obrigatórios.
- Integridade referencial.
- Domínios de valores.
- Consistência monetária.
- Reconciliação de itens dos pedidos.

## Status do projeto — v0.3.0

### Evolução da camada analítica

- Conversão cambial em USD por data do pedido,
  da movimentação e da posição financeira.
- Reconciliação dos valores convertidos.
- Construção de quatro marts analíticos.
- Implementação de testes genéricos de agregação.
- Exportação automatizada dos indicadores
  de qualidade a partir dos artefatos dbt.

### Marts analíticos

| Modelo | Registros |
|---|---:|
| mart_receivables_summary | 788 |
| mart_cash_flow_daily | 24.918 |
| mart_sales_summary | 6.534 |
| mart_sales_product_summary | 155.865 |

### Qualidade de dados

| Indicador | Resultado |
|---|---:|
| Modelos dbt | 26 |
| Tabelas | 13 |
| Views | 13 |
| Testes aprovados | 419 |
| Operações aprovadas | 445/445 |
| Taxa de aprovação | 100% |
| Tempo de execução | 61,74 s |

## Roadmap

- [x] v0.1.0 — Infraestrutura, ingestão e modelagem comercial.
- [x] v0.2.0 — Modelagem e conciliação financeira.
- [x] v0.3.0 — Conversão cambial e indicadores analíticos.
- [ ] v0.4.0 — Dashboard HTML interativo.
- [ ] v0.5.0 — Ciência de dados e modelos preditivos.

## Camada de apresentação

O projeto disponibiliza uma aplicação web desenvolvida com
FastAPI, HTML, CSS e JavaScript, integrada aos marts analíticos
do PostgreSQL.

### Módulos analíticos

- Visão executiva
- Análise comercial
- Análise financeira e cambial
- Gestão de recebíveis e aging
- Monitoramento da qualidade dos dados

### Execução da aplicação

```powershell
python -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

- Dashboard: http://127.0.0.1:8000/dashboard/
- Documentação da API: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

## Qualidade e validação

| Indicador | Resultado |
|---|---:|
| Modelos dbt | 26 |
| Testes dbt aprovados | 419 |
| Testes da aplicação aprovados | 17 |
| Total de testes aprovados | 436 |
| Taxa de aprovação | 100% |

Os testes abrangem integridade referencial, unicidade,
reconciliação financeira, consistência monetária,
validação de parâmetros da API e disponibilidade
dos arquivos estáticos do dashboard.

```powershell
python -m pytest .\tests\test_api.py -v
```

## Versão

v0.4.0 — FastAPI, dashboard analítico e testes da aplicação.

## Autor

Hérico Gouveia — Profissional de Dados, bacharel em Estatística pela UFPB e graduado em Análise e Desenvolvimento de Sistemas pela Estácio.