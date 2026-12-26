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

## Status do módulo financeiro

- Ingestão de parcelas e pagamentos concluída.
- Rastreabilidade dos lotes implementada.
- Três modelos staging construídos.
- 35 testes na camada Bronze aprovados.
- 37 testes na camada Silver aprovados.

**Resultado: 72 testes financeiros aprovados, sem erros.**

## Próximas etapas

- Modelagem financeira na camada intermediate.
- Reconciliação entre valores previstos e realizados.
- Construção dos marts financeiros.
- Indicadores de recebimentos, saldos e inadimplência.
- Exploração de técnicas de ciência de dados.

## Autor

Érico Gouveia — Profissional de Dados, bacharel em Estatística pela UFPB e graduado em Análise e Desenvolvimento de Sistemas pela Estácio.