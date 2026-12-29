# Mart histórico mensal de recebíveis (V2)

## Objetivo

Consolidar o histórico reconstruído em `int_receivables_monthly_by_batch`
na camada Gold, sem reprocessar os 30 milhões de parcelas ou os eventos
financeiros. O lote já não faz parte da granularidade analítica final.

## Granularidade e medidas

Uma linha por fechamento mensal, corte da simulação, loja, moeda original,
situação de liquidação e faixa de aging.

- `snapshot_date`: último dia do mês representado.
- `cutoff_date`: limite fixo da simulação financeira (31/12/2025).
- `snapshot_date_key`: relacionamento com a dimensão calendário.
- Valores `*_local`: moeda original, não aditivos entre moedas.
- Valores `*_usd_order`: câmbio histórico de cada pedido, preservado na
  agregação. Usar, por exemplo, recebido líquido / valor a pagar para a taxa
  acumulada de recebimento no fechamento.
- Valores `*_usd_as_of`: saldos convertidos em USD pelo câmbio da data
  do fechamento. A taxa de inadimplência monetária é saldo vencido /
  saldo aberto, ambos na mesma base cambial.
- `balance_amount_*`: saldo líquido (saldo em aberto menos excedente pago).
- Os saldos e as contagens são posições, não fluxos: não somar fechamentos ao
  longo do tempo. Percentuais são calculados após agregar as medidas no
  intervalo e nas dimensões corretas; nunca pela média dos percentuais.

A fonte cambial informa unidades locais por USD, portanto a conversão
divide o valor local pela taxa USD->local. Não há preenchimento artificial
de taxas ausentes. Os testes detectam ausência, duplicidade ou taxa inválida.

## Validação

- Unicidade e preenchimento da granularidade; dimensões referenciadas.
- Reconciliação de cada grupo e fechamento contra o intermediate.
- Reconciliação do último fechamento contra `mart_receivables_summary`.
- Validação das chaves e valores cambiais, invariantes financeiros e cobertura.
- Contagens e valores locais devem coincidir exatamente. Para os valores USD
  admite-se tolerância absoluta de um centavo por grupo.

O teste de cobertura pressupõe um único corte da simulação. Para uma nova
versão com pagamentos tardios ou outros cortes, revisar essa regra.

O pacote foi conferido com uma pequena base sintética em SQLite, após
adaptação de sintaxe PostgreSQL específica. Os cinco testes singulares
passaram no cenário esperado; também detectaram taxa ausente e valor
corrompido. O teste real dbt/PostgreSQL deverá ser executado no ambiente local.

## Limitações dos dados

Os pagamentos são simulados, não observações de operações financeiras reais.
A V2 escolhe o método de pagamento de cada pedido com probabilidade uniforme
entre cartão de crédito, cartão de débito e transferência bancária.
Portanto, em grandes volumes, a distribuição tende a aproximadamente um
terço de cada método. A distribuição não representa evidência de comportamento
real do consumidor, e não demonstra poder preditivo para inadimplência.
A simulação não representa integralmente renegociações e baixas por perdas.

## Executar

Na raiz do repositório, com o ambiente Python ativo e o banco disponível:

```powershell
dbt build --project-dir .\commerce_transform --profiles-dir .\config --select mart_receivables_monthly_snapshot test_receivables_monthly_mart_fx_rates --threads 2
```

A seleção é exclusiva do novo mart e de seus testes. O teste cambial
independente é selecionado explicitamente porque consulta o intermediate e
a fonte de câmbio. Não use seleção de
ancestrais nem build completo: as tabelas de origem já estão materializadas.

Após aprovação, valide os 116 fechamentos e reconcilie os valores de
31/12/2025. API e frontend não são modificados por este pacote.
