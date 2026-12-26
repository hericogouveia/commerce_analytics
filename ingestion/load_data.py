import argparse
import csv
import os

from pathlib import Path
from contextlib import closing
from uuid import uuid4
from dotenv import load_dotenv

import psycopg2
from psycopg2 import sql


# Configuracao do ambiente
ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


# Catalogo de fontes
TABLES = {
    "currencyexchange": {
        "file": "currencyexchange.csv",
        "columns": [
            "date",
            "fromcurrency",
            "tocurrency",
            "exchange"
        ]
    },
    "product": {
        "file": "product.csv",
        "columns": [
            "productkey",
            "productcode",
            "productname",
            "manufacturer",
            "brand",
            "color",
            "weightunit",
            "weight",
            "cost",
            "price",
            "categorykey",
            "categoryname",
            "subcategorykey",
            "subcategoryname"
        ]
    },
    "store": {
        "file": "store.csv",
        "columns": [
            "storekey",
            "storecode",
            "geoareakey",
            "countrycode",
            "countryname",
            "state",
            "opendate",
            "closedate",
            "description",
            "squaremeters",
            "status"
        ]
    },
    "date": {
        "file": "date.csv",
        "columns": [
            "date",
            "datekey",
            "year",
            "yearquarter",
            "yearquarternumber",
            "quarter",
            "yearmonth",
            "yearmonthshort",
            "yearmonthnumber",
            "month",
            "monthshort",
            "monthnumber",
            "dayofweek",
            "dayofweekshort",
            "dayofweeknumber",
            "workingday",
            "workingdaynumber"
        ]
    },
    "customer": {
        "file": "customer.csv",
        "columns": [
            "customerkey",
            "geoareakey",
            "startdt",
            "enddt",
            "continent",
            "gender",
            "title",
            "givenname",
            "middleinitial",
            "surname",
            "streetaddress",
            "city",
            "state",
            "statefull",
            "zipcode",
            "country",
            "countryfull",
            "birthday",
            "age",
            "occupation",
            "company",
            "vehicle",
            "latitude",
            "longitude"
        ]
    },
    "orders": {
        "file": "orders.csv",
        "columns": [
            "orderkey",
            "customerkey",
            "storekey",
            "orderdate",
            "deliverydate",
            "currencycode"
        ]
    },
    "orderrows": {
        "file": "orderrows.csv",
        "columns": [
            "orderkey",
            "linenumber",
            "productkey",
            "quantity",
            "unitprice",
            "netprice",
            "unitcost"
        ]
    }
}


def load_table(table):

    config = TABLES[table]
    batch_id = str(uuid4())

    arquivos = list(
        (ROOT / "data" / "contoso").rglob(config["file"])
    )

    if len(arquivos) != 1:
        raise RuntimeError("Arquivo ausente ou duplicado.")

    csv_path = arquivos[0]

    destino = sql.Identifier("raw", table)

    colunas = sql.SQL(", ").join(
        sql.Identifier(c)
        for c in config["columns"]
    )

    # Conexao com PostgreSQL
    with closing(psycopg2.connect(
        host="127.0.0.1",
        port=5433,
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["INGESTION_USER"],
        password=os.environ["INGESTION_PASSWORD"]
    )) as conn:

        with conn, conn.cursor() as cur:

            # Protecao contra cargas repetidas
            cur.execute(
                sql.SQL("""
                    LOCK TABLE {}
                    IN SHARE ROW EXCLUSIVE MODE
                """).format(destino)
            )

            cur.execute(
                sql.SQL("""
                    SELECT EXISTS (SELECT 1 FROM {})
                """).format(destino)
            )

            if cur.fetchone()[0]:
                raise RuntimeError(
                    f"A tabela {table} ja possui dados."
                )

            # Tabela temporaria baseada na estrutura de destino
            cur.execute(
                sql.SQL("""
                    CREATE TEMP TABLE tmp_ingest
                    ON COMMIT DROP AS
                    SELECT {}
                    FROM {}
                    WITH NO DATA
                """).format(colunas, destino)
            )

            # Validacao do arquivo e carga
            with csv_path.open(
                "r",
                encoding="utf-8-sig",
                newline=""
            ) as arquivo:

                cabecalho = next(csv.reader(arquivo))
                cabecalho = [c.lower() for c in cabecalho]

                if cabecalho != config["columns"]:
                    raise RuntimeError(
                        "Cabecalho diferente do esperado."
                    )

                arquivo.seek(0)

                comando = sql.SQL("""
                    COPY tmp_ingest ({})
                    FROM STDIN
                    WITH (FORMAT CSV, HEADER TRUE)
                """).format(colunas)

                cur.copy_expert(
                    comando.as_string(cur),
                    arquivo
                )

            # Transferencia para Bronze
            cur.execute(
                sql.SQL("""
                    INSERT INTO {} ({}, _batch_id)
                    SELECT {}, %s::uuid
                    FROM tmp_ingest
                """).format(destino, colunas, colunas),
                (batch_id,)
            )

            total = cur.rowcount

            if total == 0:
                raise RuntimeError("Nenhum registro carregado.")

    print("Ingestao concluida com sucesso!")
    print(f"Tabela: raw.{table}")
    print(f"Lote: {batch_id}")
    print(f"Registros importados: {total}")


# Interface de linha de comando
if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--table",
        required=True,
        choices=TABLES.keys()
    )

    args = parser.parse_args()

    load_table(args.table)