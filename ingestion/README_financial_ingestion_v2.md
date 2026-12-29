# Ingestao financeira V2 — carteira isolada

Requer o simulador V2 entregue anteriormente e a camada Gold comercial validada.
Este pacote acrescenta arquivos novos, nao substitui o simulador V1, V2
ou o loader V1. Nenhuma tabela existente em raw, dev_silver ou dev_gold e alterada.

## Arquitetura

- Leitura de dev_gold.fct_orders e dim_date com a conta de leitura DBT
  existente, via api.database.connect. Um snapshot de leitura repetivel
  por lote; nao reconstruir Gold enquanto a carga V2 esta em andamento.
- Gravacao com a conta de ingestao em raw_finance_v2. O setup utiliza
  temporariamente o administrador configurado no .env.
- Cursor de servidor de 10 mil pedidos e COPY CSV em memoria por bloco.
- Commit por lote comercial, lock consultivo transacional e metadados de
  origem, corte, identificador, versao e fingerprint UTF-8 do gerador.
- Reconciliacao dos limites/chaves e contagens do lote Bronze, centavos
  locais por pedido, contagens fisicas inseridas e auditoria dos lotes.
- A mesma versao de gerador, hashes de origem e data de corte em todos os
  lotes. Nao atualizar o gerador nem a Gold durante a carga.
- A carteira V1 continua separada. Nao ha script de exclusao ou troca de schema,
  e os modelos dbt/API continuam apontando para a carteira V1 ate uma futura
  migracao validada.

## Primeiro teste

Na raiz do projeto e dentro do ambiente virtual:

```powershell
python -m pytest .\tests\test_financial_ingestion_v2.py -v
python -m ingestion.setup_financial_v2
python -m ingestion.audit_financial_v2
```

Se o schema tiver acabado de ser criado, a auditoria deve mostrar zero lotes,
pedidos, parcelas e movimentos.

Execute o teste intencional de falha DEPOIS dos COPY e do registro de controle,
mas ANTES do commit:

```powershell
python -m ingestion.load_payments_v2 --batch 1 --as-of 2025-12-31 --simulate-failure
python -m ingestion.audit_financial_v2
```

O primeiro comando deve retornar erro FALHA SIMULADA ANTES DO COMMIT,
precedido do aviso ROLLBACK. O segundo deve confirmar zero registros.
Qualquer outro erro deve ser investigado antes de prosseguir.

## Carga real do primeiro lote

```powershell
python -m ingestion.load_payments_v2 --batch 1 --as-of 2025-12-31
python -m ingestion.audit_financial_v2
python -m ingestion.load_payments_v2 --batch 1 --as-of 2025-12-31
```

A carga deve representar os 10.000 pedidos do primeiro lote comercial, e a
auditoria deve apresentar all_reconciled=true. A reexecucao deve indicar
que o lote ja foi processado, sem novas insercoes.

## Limitacoes

Testes unitarios da logica do carregador utilizam cursores simulados; a
validacao SQL e transacional real depende dos testes locais acima.
A auditoria completa agrupa registros por lote e pode ser custosa no volume
historico final. A unicidade global de parcelas/movimentos e a reconciliacao
financeira de fato Gold serao validadas posteriormente com testes dbt.
A carga V2 possui data de corte fixa por cenario; nao suporta atualizar
a data de corte de um lote concluido. Nenhum dado financeiro real e
inferido das probabilidades da simulacao.
