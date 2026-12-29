# Histórico mensal de recebíveis

A página Recebíveis passa a consultar `dev_gold.mart_receivables_monthly_snapshot`.
Os endpoints existentes mantêm os mesmos nomes e campos, mas aceitam os
fechamentos mensais publicados por `GET /api/recebiveis/filtros`.
Sem data de referência, os cartões usam o fechamento mais recente de toda
a carteira. Uma data que não seja fim de mês retorna HTTP 400; uma posição
não publicada retorna HTTP 404.

Novo endpoint:

```
GET /api/recebiveis/evolucao?date_from=2020-01-01&date_to=2025-12-31&currency_code=USD
```

Os parâmetros de data são opcionais e inclusivos, assim como os filtros
`country_code`, `store_key` e `currency_code`. Cada linha contém a posição de um
mês, os valores em USD, os percentuais agregados e os quatro valores vencidos
por faixa de atraso. As posições não podem ser somadas ao longo do tempo.
Taxas com denominador nulo ou zero ficam indisponíveis (JSON null); o gráfico
não as representa como zero.

Painel: a data de referência controla cartões, situação, aging e mercado.
O histórico começa na data inicial escolhida (ou no início da série), sempre
terminando na referência selecionada. Assim, a posição de 2020 não é misturada
a dados de meses posteriores. Os filtros globais são aplicados a todas as
consultas. A tabela histórica mostra os últimos 12 fechamentos selecionados.

As taxas de recebimento usam o câmbio do pedido; a inadimplência monetária
compara saldo vencido e saldo em aberto pelo câmbio de cada fechamento.
A base financeira é sintética. A distribuição por meio de pagamento na V2
é uniforme por construção; não é evidência de comportamento real dos clientes.
A V2 não incorpora toda a complexidade de baixas, renegociações e perdas.

Os demais módulos e o ajuste de precisão dos rótulos de meios de pagamento
permanecem inalterados. O painel Qualidade ainda depende da atualização
consolidada dos artefatos de execução e dos controles da V2, em etapa própria.
