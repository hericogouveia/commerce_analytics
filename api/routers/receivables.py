from calendar import monthrange
from datetime import date

from fastapi import APIRouter, Depends, HTTPException

from api.database import query
from api.filters import build_filters


router = APIRouter(
    prefix="/api/recebiveis",
    tags=["Recebiveis"]
)


RECEIVABLES = """
    FROM dev_gold.mart_receivables_monthly_snapshot m

    INNER JOIN dev_gold.dim_date d
        ON m.snapshot_date_key = d.date_key

    INNER JOIN dev_gold.dim_store s
        ON m.store_key = s.store_key
"""


def receivable_filters(
    as_of_date: date | None = None,
    country_code: str | None = None,
    store_key: int | None = None,
    currency_code: str | None = None
):

    if as_of_date is not None:
        if as_of_date.day != monthrange(as_of_date.year, as_of_date.month)[1]:
            raise HTTPException(
                status_code=400,
                detail="A data de referencia deve ser um fechamento mensal"
            )

        available = query("""
            SELECT EXISTS (
                SELECT 1
                FROM dev_gold.mart_receivables_monthly_snapshot
                WHERE snapshot_date = %s
            ) AS available
        """, [as_of_date])[0]["available"]

        if not available:
            raise HTTPException(
                status_code=404,
                detail="Fechamento mensal indisponivel"
            )

    where, params = build_filters(
        country_code=country_code,
        store_key=store_key,
        currency_code=currency_code
    )

    # Exact one-month position. The default is the global latest snapshot,
    # not the sum of the time series and not the last month of a filtered store.
    where += """
        AND d.calendar_date = COALESCE(
            %s::DATE,
            (SELECT MAX(snapshot_date)
             FROM dev_gold.mart_receivables_monthly_snapshot)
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


@router.get("/evolucao")
def evolucao(
    date_from: date | None = None,
    date_to: date | None = None,
    country_code: str | None = None,
    store_key: int | None = None,
    currency_code: str | None = None
):
    """Monthly positions, never a sum across different snapshots."""
    where, params = build_filters(
        date_from=date_from,
        date_to=date_to,
        country_code=country_code,
        store_key=store_key,
        currency_code=currency_code
    )

    return query(f"""
        SELECT
            d.calendar_date AS period,
            SUM(m.installment_count)::BIGINT AS installments,
            SUM(m.outstanding_installment_count)::BIGINT AS outstanding_installments,
            SUM(m.overdue_installment_count)::BIGINT AS overdue_installments,

            ROUND(SUM(m.payable_amount_usd_order), 2) AS payable_usd,
            ROUND(SUM(m.net_received_amount_usd_order), 2) AS net_received_usd,
            ROUND(SUM(m.outstanding_amount_usd_as_of), 2) AS outstanding_usd,
            ROUND(SUM(m.overdue_amount_usd_as_of), 2) AS overdue_usd,

            ROUND(
                100.0 * SUM(m.net_received_amount_usd_order)
                / NULLIF(SUM(m.payable_amount_usd_order), 0), 2
            ) AS collection_rate_pct,

            ROUND(
                100.0 * SUM(m.overdue_installment_count)
                / NULLIF(SUM(m.installment_count), 0), 2
            ) AS overdue_installment_pct,

            ROUND(
                100.0 * SUM(m.overdue_amount_usd_as_of)
                / NULLIF(SUM(m.outstanding_amount_usd_as_of), 0), 2
            ) AS overdue_rate_pct,

            ROUND(SUM(CASE WHEN m.aging_bucket = '01-30'
                THEN m.overdue_amount_usd_as_of ELSE 0 END), 2) AS overdue_01_30_usd,
            ROUND(SUM(CASE WHEN m.aging_bucket = '31-60'
                THEN m.overdue_amount_usd_as_of ELSE 0 END), 2) AS overdue_31_60_usd,
            ROUND(SUM(CASE WHEN m.aging_bucket = '61-90'
                THEN m.overdue_amount_usd_as_of ELSE 0 END), 2) AS overdue_61_90_usd,
            ROUND(SUM(CASE WHEN m.aging_bucket = '91+'
                THEN m.overdue_amount_usd_as_of ELSE 0 END), 2) AS overdue_91_plus_usd

        {RECEIVABLES}
        WHERE {where}
        GROUP BY 1
        ORDER BY 1
    """, params)


@router.get("/filtros")
def filtros():

    return query("""
        SELECT DISTINCT snapshot_date AS as_of_date
        FROM dev_gold.mart_receivables_monthly_snapshot
        ORDER BY 1 DESC
    """)
