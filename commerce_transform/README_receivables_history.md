# Posições mensais de recebíveis — piloto

Este modelo é um complemento da ampliação histórica e trabalha sobre as fatos
financeiras V2 existentes (corte simulado de 31/12/2025). Não altera as tabelas
raw da V1 ou V2, as fatos financeiras, a API ou o dashboard.

## Granularidade

Uma linha por lote financeiro, fechamento mensal, loja, moeda original,
situação de liquidação e faixa de aging. As parcelas já liquidadas permanecem
na população histórica; as parcelas de pedidos posteriores ao fechamento
não participam da posição. Recebimentos e estornos posteriores ao fechamento
também não participam.

Os valores em moeda original não podem ser somados entre moedas diferentes.
As métricas em USD nesta etapa usam o câmbio do pedido, para reconciliação.
A conversão da carteira aberta pelo câmbio de cada fechamento será feita
no mart posterior.

## Método

São calculados intervalos de saldo constante entre eventos mensais de
pagamento, com subdivisão nas mudanças de aging. Cada intervalo contribui
com um delta positivo no início e negativo no fim. Só as chaves agregadas
são expandidas em meses; o algoritmo evita o produto cartesiano de todas
as parcelas por todos os fechamentos.

Materialização incremental append: lotes V2 já processados são ignorados.
Essa estratégia pressupõe fatos e lotes imutáveis, mesma versão de geração
e corte de fim de mês. Não equivale a atualização incremental de novas
datas de corte ou de pagamentos tardios. Não use full-refresh para o piloto.
Uma reconstrução de lote corrigido exigirá estratégia específica.

## Executar o piloto

No PowerShell, na raiz do projeto, com a venv ativa e o PostgreSQL disponível:

```powershell
python -m pytest .\tests\test_receivables_monthly_algorithm.py -v

dbt run --project-dir .\commerce_transform --profiles-dir .\config --select int_receivables_monthly_by_batch --vars "receivables_snapshot_batch: 1" --threads 1

dbt test --project-dir .\commerce_transform --profiles-dir .\config --select int_receivables_monthly_by_batch --vars "receivables_snapshot_batch: 1" --threads 1
```

O teste de referência reconstitui diretamente as posições do lote 1 em
31/05/2016, 30/09/2016 e 31/12/2025, sem usar a técnica de intervalos.
Outro teste reconcilia o fechamento final com as métricas da fato, por
loja e moeda. Há testes de invariantes, completude e unicidade do grão.
Os testes Python são testes locais do algoritmo, não execução SQL.

O lote 1 contém 10.000 pedidos e 30.974 parcelas. Esperam-se 116
fechamentos mensais, 30.974 parcelas representadas no fechamento final
e todos os testes aprovados. O tempo deve ser medido no banco local.
Não execute os demais lotes nem publique a nova versão antes da validação.

