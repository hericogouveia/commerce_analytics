import os

from pathlib import Path
from contextlib import closing

import psycopg2

from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT / ".env")


def connect():

    conn = psycopg2.connect(
        host="127.0.0.1",
        port=5433,
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["DBT_USER"],
        password=os.environ["DBT_ENV_SECRET_PASSWORD"],
        connect_timeout=5
    )

    conn.set_session(readonly=True)

    return conn


def query(sql, params=None):

    with closing(connect()) as conn:

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cur:

            cur.execute(sql, params)

            return [
                dict(row)
                for row in cur.fetchall()
            ]