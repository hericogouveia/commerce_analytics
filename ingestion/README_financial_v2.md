# Simulador financeiro V2 — teste de conceito

## Escopo

Implementacao paralela do gerador, sem substituir `generate_payments.py`,
`load_payments.py` ou as tabelas financeiras vigentes.

A origem dos valores dos pedidos continua Contoso; todos os movimentos,
perfis financeiros e probabilidades sao sinteticos. Os percentis monetarios
utilizados nos intervalos foram estimados a partir de 195.071 pedidos na
base comercial. As probabilidades de pagamento nao foram estimadas de dados
financeiros reais.

- Perfis latentes persistentes por cliente: regular (70%), variavel (22%) e
  pressionado (8%) — probabilidades-alvo por cliente, nao observacoes reais.
- Quantidade de parcelas condicionada ao valor em USD do pedido.
- Pagamentos antecipados, pontuais, tardios, parciais, divididos e reversoes.
- Efeito limitado do valor e um cenario sazonal artificial (janeiro/dezembro).
- Identidades e valores reproduciveis; a data de corte filtra eventos,
  mas nao muda os eventos anteriormente gerados.
- Centavos locais exatos; sem soma de valores de moedas diferentes.
- Perfil latente exclusivamente para diagnostico de simulacao; nao deve ser
  utilizado como feature observavel de um modelo preditivo.

## Instalar e validar

Extraia o ZIP na raiz do projeto, sem substituir os arquivos V1.

```powershell
python -m pytest .\tests\test_financial_generator_v2.py -v
python -m ingestion.pilot_payments_v2
```

O piloto consulta a tabela existente `dev_gold.fct_orders` e a dimensao
de datas numa sessao SQL somente leitura; nenhuma parcela ou movimentacao
e gravada no PostgreSQL. A amostra SYSTEM de 0,3% e aproximada, por blocos,
portanto seu tamanho e composicao podem variar com a disposicao fisica da tabela.
O diagnostico D+30 considera somente parcelas com vencimento mais 30 dias
ate a data de corte (31/12/2025). Uma parcela tem saldo em aberto em D+30 se
o valor liquido recebido ate esse dia for inferior ao valor exigivel.
Nao e uma probabilidade de inadimplencia validada em dados reais.

## Proximos passos (nao incluidos)

Apos aprovacao do piloto, implementar ingestion V2 para gravacao em tabelas
separadas, preferencialmente por COPY em lote, reconciliacao e metadados de
versao/seed/data de corte. Somente depois da validacao completa avaliar a troca
das fontes financeiras. O historico mensal sera produzido a partir dos eventos,
sem multiplicar todas as parcelas por todos os meses.
