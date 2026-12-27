from datetime import date

from fastapi import APIRouter, Query, HTTPException

from api.database import query
from api.filters import build_filters


router = APIRouter(
    prefix="/api/comercial",
    tags=["Comercial"]
)


@router.get("/indicadores")
def indicadores(
    date_from: date | None = None,
    date_to: date | None = None,
    country_code: str | None = None,
    store_key: int | None = None,
    currency_code: str | None = None
):

    where, params = build_filters(
        date_from,
        date_to,
        country_code,
        store_key,
        currency_code
    )

    return query(f"""
        SELECT
            COALESCE(SUM(m.order_count), 0)::BIGINT AS orders,

            COALESCE(SUM(m.item_count), 0)::BIGINT AS items,

            COALESCE(SUM(m.total_quantity), 0)::BIGINT AS quantity,

            ROUND(
                COALESCE(SUM(m.gross_amount_usd), 0), 2
            ) AS gross_revenue_usd,

            ROUND(
                COALESCE(SUM(m.net_amount_usd), 0), 2
            ) AS net_revenue_usd,

            ROUND(
                COALESCE(SUM(m.gross_margin_usd), 0), 2
            ) AS gross_margin_usd,

            ROUND(
                100.0 * SUM(m.gross_margin_usd)
                / NULLIF(SUM(m.net_amount_usd), 0),
                2
            ) AS margin_pct,

            ROUND(
                SUM(m.net_amount_usd)
                / NULLIF(SUM(m.order_count), 0),
                2
            ) AS average_ticket_usd

        FROM dev_gold.mart_sales_summary m

        INNER JOIN dev_gold.dim_date d
            ON m.order_date_key = d.date_key

        INNER JOIN dev_gold.dim_store s
            ON m.store_key = s.store_key

        WHERE {where}
    """, params)[0]


@router.get("/evolucao")
def evolucao(
    date_from: date | None = None,
    date_to: date | None = None,
    country_code: str | None = None,
    store_key: int | None = None,
    currency_code: str | None = None
):

    where, params = build_filters(
        date_from,
        date_to,
        country_code,
        store_key,
        currency_code
    )

    return query(f"""
        SELECT
            DATE_TRUNC(
                'month',
                d.calendar_date
            )::DATE AS month,

            SUM(m.order_count)::BIGINT AS orders,

            ROUND(
                SUM(m.net_amount_usd), 2
            ) AS revenue_usd,

            ROUND(
                SUM(m.gross_margin_usd), 2
            ) AS margin_usd

        FROM dev_gold.mart_sales_summary m

        INNER JOIN dev_gold.dim_date d
            ON m.order_date_key = d.date_key

        INNER JOIN dev_gold.dim_store s
            ON m.store_key = s.store_key

        WHERE {where}

        GROUP BY 1
        ORDER BY 1

    """, params)


@router.get("/filtros")
def filtros():

    dates = query("""
        SELECT
            MIN(d.calendar_date) AS min_date,
            MAX(d.calendar_date) AS max_date

        FROM dev_gold.mart_sales_summary m

        INNER JOIN dev_gold.dim_date d
            ON m.order_date_key = d.date_key
    """)[0]

    stores = query("""
        SELECT DISTINCT
            s.store_key,
            s.store_description,
            s.country_code,
            s.country_name

        FROM dev_gold.mart_sales_summary m

        INNER JOIN dev_gold.dim_store s
            ON m.store_key = s.store_key

        ORDER BY s.country_name, s.store_description
    """)

    currencies = query("""
        SELECT DISTINCT currency_code
        FROM dev_gold.mart_sales_summary
        ORDER BY currency_code
    """)

    return {
        "dates": dates,
        "stores": stores,
        "currencies": currencies
    }

@router.get("/produtos")
def produtos(
    month_from: date | None = None,
    month_to: date | None = None,
    country_code: str | None = None,
    store_key: int | None = None,
    currency_code: str | None = None,
    limit: int = Query(10, ge=1, le=100)
):

    for month in (month_from, month_to):

        if month and month.day != 1:

            raise HTTPException(
                status_code=400,
                detail="Informe o primeiro dia do mes"
            )

    where, params = build_filters(
        month_from,
        month_to,
        country_code,
        store_key,
        currency_code,
        date_column="m.order_month"
    )

    params.append(limit)

    return query(f"""
        WITH product_sales AS (

            SELECT
                p.product_key,
                p.product_name,
                p.category_name,
                p.brand,

                SUM(m.total_quantity)::BIGINT
                    AS quantity,

                SUM(m.net_amount_usd)
                    AS revenue_usd,

                SUM(m.gross_margin_usd)
                    AS margin_usd

            FROM dev_gold.mart_sales_product_summary m

            INNER JOIN dev_gold.dim_product p
                ON m.product_key = p.product_key

            INNER JOIN dev_gold.dim_store s
                ON m.store_key = s.store_key

            WHERE {where}

            GROUP BY 1, 2, 3, 4

        )

        SELECT
            ROW_NUMBER() OVER (
                ORDER BY revenue_usd DESC, product_key
            ) AS ranking,

            product_key,
            product_name,
            category_name,
            brand,
            quantity,

            ROUND(revenue_usd, 2) AS revenue_usd,
            ROUND(margin_usd, 2) AS margin_usd,

            ROUND(
                100.0 * margin_usd
                / NULLIF(revenue_usd, 0),
                2
            ) AS margin_pct,

            ROUND(
                100.0 * revenue_usd
                / NULLIF(SUM(revenue_usd) OVER (), 0),
                2
            ) AS share_pct,

            ROUND(
                100.0 * SUM(revenue_usd) OVER (
                    ORDER BY revenue_usd DESC, product_key
                    ROWS BETWEEN UNBOUNDED PRECEDING
                    AND CURRENT ROW
                )
                / NULLIF(SUM(revenue_usd) OVER (), 0),
                2
            ) AS cumulative_pct

        FROM product_sales

        ORDER BY ranking

        LIMIT %s

    """, params)

@router.get("/paises")
def paises(
    date_from: date | None = None,
    date_to: date | None = None,
    country_code: str | None = None,
    store_key: int | None = None,
    currency_code: str | None = None
):

    where, params = build_filters(
        date_from,
        date_to,
        country_code,
        store_key,
        currency_code
    )

    return query(f"""
        SELECT
            s.country_code,
            s.country_name,

            SUM(m.order_count)::BIGINT AS orders,

            ROUND(
                SUM(m.net_amount_usd), 2
            ) AS revenue_usd,

            ROUND(
                SUM(m.gross_margin_usd), 2
            ) AS margin_usd,

            ROUND(
                100.0 * SUM(m.gross_margin_usd)
                / NULLIF(SUM(m.net_amount_usd), 0),
                2
            ) AS margin_pct

        FROM dev_gold.mart_sales_summary m

        INNER JOIN dev_gold.dim_date d
            ON m.order_date_key = d.date_key

        INNER JOIN dev_gold.dim_store s
            ON m.store_key = s.store_key

        WHERE {where}

        GROUP BY 1, 2

        ORDER BY revenue_usd DESC

    """, params)