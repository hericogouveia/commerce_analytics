from pathlib import Path
from contextlib import closing
from uuid import uuid4
from dotenv import load_dotenv
import os
import psycopg2

# Configuracao
ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT / ".env")

arquivos = list(
    (ROOT / "data" / "contoso").rglob("currencyexchange.csv")
)

if len(arquivos) != 1:
    raise RuntimeError("Arquivo de origem ausente ou duplicado.")

CSV_PATH = arquivos[0]
batch_id = str(uuid4())

# Conexao
with closing(psycopg2.connect(
    host="127.0.0.1",
    port=5433,
    dbname=os.environ["POSTGRES_DB"],
    user=os.environ["INGESTION_USER"],
    password=os.environ["INGESTION_PASSWORD"]
)) as conn:

    with conn:
        with conn.cursor() as cur:

            # Protecao contra a repeticao da carga inicial
            cur.execute("""
                LOCK TABLE raw.currencyexchange
                IN SHARE ROW EXCLUSIVE MODE
            """)

            cur.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM raw.currencyexchange
                )
            """)

            if cur.fetchone()[0]:
                raise RuntimeError("Tabela ja possui dados.")

            # Tabela temporaria
            cur.execute("""
                CREATE TEMP TABLE tmp_currencyexchange (
                    date TEXT,
                    fromcurrency TEXT,
                    tocurrency TEXT,
                    exchange TEXT
                ) ON COMMIT DROP
            """)

            # Carga em massa
            with CSV_PATH.open(
                "r",
                encoding="utf-8-sig",
                newline=""
            ) as arquivo:

                cur.copy_expert("""
                    COPY tmp_currencyexchange
                    FROM STDIN
                    WITH (FORMAT CSV, HEADER TRUE)
                """, arquivo)

            # Transferencia para Bronze
            cur.execute("""
                INSERT INTO raw.currencyexchange (
                    date,
                    fromcurrency,
                    tocurrency,
                    exchange,
                    _batch_id
                )
                SELECT
                    date,
                    fromcurrency,
                    tocurrency,
                    exchange,
                    %s::uuid
                FROM tmp_currencyexchange
            """, (batch_id,))

            total = cur.rowcount

print("Ingestao concluida com sucesso!")
print(f"Lote: {batch_id}")
print(f"Registros importados: {total}")