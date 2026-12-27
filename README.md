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

## Status do projeto — v0.2.0

O módulo comercial e financeiro está implementado e validado,
abrangendo as camadas Bronze, Silver e Gold.

### Modelagem financeira

- Geração de parcelas e movimentações financeiras simuladas.
- Tratamento de descontos, pagamentos parciais e estornos.
- Conciliação entre valores comerciais e financeiros.
- Cálculo de saldo devedor e inadimplência.
- Classificação de recebíveis por faixas de atraso (aging).
- Rastreabilidade dos lotes de ingestão.
- Contratos de dados nas tabelas fato.

### Tabelas fato financeiras

| Modelo | Granularidade | Registros |
|---|---|---:|
| fct_payments | Movimentação financeira | 209.335 |
| fct_payment_installments | Pedido e parcela | 289.427 |

### Volumetria financeira

| Indicador | Resultado |
|---|---:|
| Data de referência | 30/09/2016 |
| Lotes financeiros | 2 |
| Pedidos processados | 100.000 |
| Parcelas | 289.427 |
| Movimentações financeiras | 209.335 |
| Parcelas quitadas | 160.013 |
| Parcelas inadimplentes | 39.506 |
| Moedas | 5 |

### Qualidade de dados

Resultado da execução completa do dbt build:

| Indicador | Resultado |
|---|---:|
| Modelos dbt | 22 |
| Tabelas | 9 |
| Views | 13 |
| Testes de qualidade aprovados | 293 |
| Operações aprovadas | 315/315 |
| Erros | 0 |
| Advertências | 0 |
| Tempo de execução | 43,63 s |

Os testes contemplam integridade referencial, unicidade,
consistência monetária, cobertura de registros, reconciliação
financeira e controle dos lotes de ingestão.

## Roadmap

- [x] v0.1.0 — Infraestrutura, ingestão e modelagem comercial.
- [x] v0.2.0 — Modelagem e conciliação financeira.
- [ ] v0.3.0 — Conversão cambial e indicadores analíticos.
- [ ] v0.4.0 — Dashboard HTML interativo.
- [ ] v0.5.0 — Ciência de dados e modelos preditivos.

## Camada de apresentação

Os resultados serão disponibilizados por meio de um
dashboard HTML interativo, utilizando dados extraídos
da camada Gold, sem dependência de ferramentas
proprietárias de visualização.

A publicação será realizada via GitHub Pages.

## Autor

Hérico Gouveia — Profissional de Dados, bacharel em Estatística pela UFPB e graduado em Análise e Desenvolvimento de Sistemas pela Estácio.