from datetime import date

from fastapi import APIRouter, Depends

from api.database import query
from api.filters import build_filters


router = APIRouter(
    prefix="/api/recebiveis",
    tags=["Recebiveis"]
)


RECEIVABLES = """
    FROM dev_gold.mart_receivables_summary m

    INNER JOIN dev_gold.dim_date d
        ON m.as_of_date_key = d.date_key

    INNER JOIN dev_gold.dim_store s
        ON m.store_key = s.store_key
"""


def receivable_filters(
    as_of_date: date | None = None,
    country_code: str | None = None,
    store_key: int | None = None,
    currency_code: str | None = None
):

    where, params = build_filters(
        country_code=country_code,
        store_key=store_key,
        currency_code=currency_code
    )

    where += """
        AND d.calendar_date = COALESCE(
            %s::DATE,
            (
                SELECT MAX(d2.calendar_date)

                FROM dev_gold.mart_receivables_summary m2

                INNER JOIN dev_gold.dim_date d2
                    ON m2.as_of_date_key = d2.date_key
            )
        )
    """

    params.append(as_of_date)

    return where, params


@router.get("/indicadores")
def indicadores(filters=Depends(receivable_filters)):

    where, params = filters

    return query(f"""
        SELECT
            MAX(d.calendar_date) AS as_of_date,

            COALESCE(
                SUM(m.installment_count), 0
            )::BIGINT AS installments,

            COALESCE(
                SUM(m.outstanding_installment_count), 0
            )::BIGINT AS outstanding_installments,

            COALESCE(
                SUM(m.overdue_installment_count), 0
            )::BIGINT AS overdue_installments,

            COALESCE(
                SUM(m.installment_count) FILTER (
                    WHERE m.settlement_status = 'paid'
                ), 0
            )::BIGINT AS paid_installments,

            ROUND(
                COALESCE(SUM(m.payable_amount_usd_order), 0),
                2
            ) AS payable_usd,

            ROUND(
                COALESCE(SUM(m.net_received_amount_usd_order), 0),
                2
            ) AS net_received_usd,

            ROUND(
                COALESCE(SUM(m.outstanding_amount_usd_as_of), 0),
                2
            ) AS outstanding_usd,

            ROUND(
                COALESCE(SUM(m.overdue_amount_usd_as_of), 0),
                2
            ) AS overdue_usd,

            ROUND(
                COALESCE(SUM(m.overpayment_amount_usd_as_of), 0),
                2
            ) AS overpayment_usd,

            ROUND(
                100.0 * SUM(m.net_received_amount_usd_order)
                / NULLIF(SUM(m.payable_amount_usd_order), 0),
                2
            ) AS collection_rate_pct,

            ROUND(
                100.0 * SUM(m.overdue_installment_count)
                / NULLIF(SUM(m.installment_count), 0),
                2
            ) AS overdue_installment_pct,

            ROUND(
                100.0 * SUM(m.overdue_amount_usd_as_of)
                / NULLIF(SUM(m.outstanding_amount_usd_as_of), 0),
                2
            ) AS overdue_rate_pct

        {RECEIVABLES}

        WHERE {where}

    """, params)[0]


@router.get("/aging")
def aging(filters=Depends(receivable_filters)):

    where, params = filters

    return query(f"""
        SELECT
            m.aging_bucket,
            m.aging_bucket_order,

            SUM(m.installment_count)::BIGINT
                AS installments,

            SUM(m.overdue_installment_count)::BIGINT
                AS overdue_installments,

            ROUND(
                SUM(m.outstanding_amount_usd_as_of), 2
            ) AS outstanding_usd,

            ROUND(
                SUM(m.overdue_amount_usd_as_of), 2
            ) AS overdue_usd

        {RECEIVABLES}

        WHERE {where}

        GROUP BY 1, 2

        ORDER BY m.aging_bucket_order

    """, params)


@router.get("/situacoes")
def situacoes(filters=Depends(receivable_filters)):

    where, params = filters

    return query(f"""
        SELECT
            m.settlement_status,

            SUM(m.installment_count)::BIGINT
                AS installments,

            ROUND(
                SUM(m.payable_amount_usd_order), 2
            ) AS payable_usd,

            ROUND(
                SUM(m.net_received_amount_usd_order), 2
            ) AS net_received_usd,

            ROUND(
                SUM(m.outstanding_amount_usd_as_of), 2
            ) AS outstanding_usd,

            ROUND(
                SUM(m.overdue_amount_usd_as_of), 2
            ) AS overdue_usd

        {RECEIVABLES}

        WHERE {where}

        GROUP BY 1

        ORDER BY installments DESC

    """, params)


@router.get("/paises")
def paises(filters=Depends(receivable_filters)):

    where, params = filters

    return query(f"""
        SELECT
            s.country_code,
            s.country_name,

            SUM(m.installment_count)::BIGINT
                AS installments,

            SUM(m.overdue_installment_count)::BIGINT
                AS overdue_installments,

            ROUND(
                SUM(m.outstanding_amount_usd_as_of), 2
            ) AS outstanding_usd,

            ROUND(
                SUM(m.overdue_amount_usd_as_of), 2
            ) AS overdue_usd,

            ROUND(
                100.0 * SUM(m.overdue_amount_usd_as_of)
                / NULLIF(SUM(m.outstanding_amount_usd_as_of), 0),
                2
            ) AS overdue_rate_pct

        {RECEIVABLES}

        WHERE {where}

        GROUP BY 1, 2

        ORDER BY overdue_usd DESC

    """, params)


@router.get("/filtros")
def filtros():

    return query("""
        SELECT DISTINCT
            d.calendar_date AS as_of_date

        FROM dev_gold.mart_receivables_summary m

        INNER JOIN dev_gold.dim_date d
            ON m.as_of_date_key = d.date_key

        ORDER BY 1 DESC
    """)