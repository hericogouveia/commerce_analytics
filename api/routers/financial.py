from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends

from api.database import query
from api.filters import build_filters


router = APIRouter(
    prefix="/api/financeiro",
    tags=["Financeiro"]
)


CASH_FLOW = """
    FROM dev_gold.mart_cash_flow_daily m

    INNER JOIN dev_gold.dim_date d
        ON m.payment_date_key = d.date_key

    INNER JOIN dev_gold.dim_store s
        ON m.store_key = s.store_key

    INNER JOIN dev_gold.dim_date a
        ON m.as_of_date_key = a.date_key
"""


def cash_filters(
    date_from: date | None = None,
    date_to: date | None = None,
    country_code: str | None = None,
    store_key: int | None = None,
    currency_code: str | None = None,
    as_of_date: date | None = None,
    payment_method: Literal[
        "credit_card",
        "debit_card",
        "bank_transfer"
    ] | None = None
):

    where, params = build_filters(
        date_from,
        date_to,
        country_code,
        store_key,
        currency_code
    )

    if as_of_date:
        where += " AND a.calendar_date = %s"
        params.append(as_of_date)

    if payment_method:
        where += " AND m.payment_method = %s"
        params.append(payment_method)

    return where, params


@router.get("/indicadores")
def indicadores(filters=Depends(cash_filters)):

    where, params = filters

    return query(f"""
        SELECT
            COALESCE(SUM(m.movement_count), 0)::BIGINT
                AS movements,

            COALESCE(SUM(m.receipt_count), 0)::BIGINT
                AS receipts,

            COALESCE(SUM(m.refund_count), 0)::BIGINT
                AS refunds,

            ROUND(
                COALESCE(SUM(m.received_amount_usd_payment), 0),
                2
            ) AS received_usd,

            ROUND(
                COALESCE(SUM(m.refund_amount_usd_payment), 0),
                2
            ) AS refunded_usd,

            ROUND(
                COALESCE(SUM(m.net_received_amount_usd_payment), 0),
                2
            ) AS net_received_usd,

            ROUND(
                COALESCE(SUM(m.net_received_amount_usd_order), 0),
                2
            ) AS net_received_order_usd,

            ROUND(
                COALESCE(SUM(m.fx_difference_usd), 0),
                2
            ) AS fx_difference_usd,

            ROUND(
                100.0 * SUM(m.refund_amount_usd_payment)
                / NULLIF(SUM(m.received_amount_usd_payment), 0),
                2
            ) AS refund_rate_pct

        {CASH_FLOW}

        WHERE {where}

    """, params)[0]


@router.get("/evolucao")
def evolucao(
    period: Literal["day", "month"] = "month",
    filters=Depends(cash_filters)
):

    where, params = filters

    return query(f"""
        SELECT
            DATE_TRUNC(
                %s,
                d.calendar_date
            )::DATE AS period,

            SUM(m.movement_count)::BIGINT AS movements,

            ROUND(
                SUM(m.received_amount_usd_payment), 2
            ) AS received_usd,

            ROUND(
                SUM(m.refund_amount_usd_payment), 2
            ) AS refunded_usd,

            ROUND(
                SUM(m.net_received_amount_usd_payment), 2
            ) AS net_received_usd

        {CASH_FLOW}

        WHERE {where}

        GROUP BY 1
        ORDER BY 1

    """, [period, *params])


@router.get("/meios-pagamento")
def meios_pagamento(filters=Depends(cash_filters)):

    where, params = filters

    return query(f"""
        SELECT
            m.payment_method,

            SUM(m.movement_count)::BIGINT
                AS movements,

            SUM(m.receipt_count)::BIGINT
                AS receipts,

            SUM(m.refund_count)::BIGINT
                AS refunds,

            ROUND(
                SUM(m.received_amount_usd_payment), 2
            ) AS received_usd,

            ROUND(
                SUM(m.refund_amount_usd_payment), 2
            ) AS refunded_usd,

            ROUND(
                SUM(m.net_received_amount_usd_payment), 2
            ) AS net_received_usd

        {CASH_FLOW}

        WHERE {where}

        GROUP BY 1

        ORDER BY net_received_usd DESC

    """, params)


@router.get("/moedas")
def moedas(filters=Depends(cash_filters)):

    where, params = filters

    return query(f"""
        SELECT
            m.currency_code,

            SUM(m.movement_count)::BIGINT
                AS movements,

            ROUND(
                SUM(m.net_received_amount_local), 2
            ) AS net_received_local,

            ROUND(
                SUM(m.net_received_amount_usd_order), 2
            ) AS net_received_order_usd,

            ROUND(
                SUM(m.net_received_amount_usd_payment), 2
            ) AS net_received_usd,

            ROUND(
                SUM(m.fx_difference_usd), 2
            ) AS fx_difference_usd

        {CASH_FLOW}

        WHERE {where}

        GROUP BY 1

        ORDER BY net_received_usd DESC

    """, params)


@router.get("/filtros")
def filtros():

    dates = query(f"""
        SELECT
            MIN(d.calendar_date) AS min_date,
            MAX(d.calendar_date) AS max_date

        {CASH_FLOW}
    """)[0]

    as_of_dates = query(f"""
        SELECT DISTINCT
            a.calendar_date AS as_of_date

        {CASH_FLOW}

        ORDER BY 1
    """)

    payment_methods = query("""
        SELECT DISTINCT payment_method

        FROM dev_gold.mart_cash_flow_daily

        ORDER BY 1
    """)

    return {
        "dates": dates,
        "as_of_dates": as_of_dates,
        "payment_methods": payment_methods
    }